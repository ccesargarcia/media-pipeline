"""
Workflow Especializado em 2 Passagens para Tradução de Uzak Şehir (Longe Demais)
Suporta um único episódio ou um lote em sequência (pipeline de episódios, 4 agentes paralelos por episódio).
Uso via run_workflow:
  Args: {"episodes": [56, 57, 58], "season": "Segunda Temporada", "distribute": true}
  ou:   {"episode": 56, "season": "Segunda Temporada", "distribute": true}
"""
import json
import math
import shutil
import socket
import subprocess
from pathlib import Path

episodes = [int(x) for x in args["episodes"]] if "episodes" in args else [int(args["episode"])]
season = args.get("season", "Segunda Temporada")
distribute = bool(args.get("distribute", True))

MEDIA_DIR = Path("/data/data/com.termux/files/home/media-pipeline")

translate_schema = {
    "type": "object",
    "properties": {
        "chunk_id": {"type": "integer"},
        "blocks_written": {"type": "integer"},
        "output_path": {"type": "string"},
    },
    "required": ["chunk_id", "blocks_written", "output_path"],
}

review_schema = {
    "type": "object",
    "properties": {
        "chunk_id": {"type": "integer"},
        "fixes_count": {"type": "integer"},
        "gender_fixes": {"type": "integer"},
        "summary": {"type": "string"},
    },
    "required": ["chunk_id", "fixes_count", "gender_fixes", "summary"],
}


async def process_episode(ep: int):
    work_base = MEDIA_DIR / "work_uzak_sehir" / f"ep{ep}"
    work_base.mkdir(parents=True, exist_ok=True)
    stem = f"Uzak_Sehir_-_Episode_{ep:02d}"
    en_srt = work_base / f"{stem}.en.srt"

    # ==========================================================================
    # FASE 1: PREPARAÇÃO (LOCAL -> FTP -> SUBTITLECAT)
    # ==========================================================================
    phase(f"Ep {ep} — Fase 1: Preparação")
    prep = subprocess.run(
        ["python3", str(MEDIA_DIR / "workflows/uzak_cli.py"), "prepare", str(ep), "--season", season],
        capture_output=True, text=True, check=True,
    )
    log(prep.stdout.strip())

    raw_blocks = [b.strip() for b in en_srt.read_text(encoding="utf-8-sig").strip().split("\n\n") if b.strip()]
    total_blocks = len(raw_blocks)

    chunks_meta = []
    for cid in range(1, 5):
        c_en = work_base / f"chunk{cid}.en.srt"
        if not c_en.exists():
            break
        c_blks = [b.strip() for b in c_en.read_text(encoding="utf-8-sig").strip().split("\n\n") if b.strip()]
        chunks_meta.append({
            "cid": cid,
            "first_id": int(c_blks[0].splitlines()[0]),
            "last_id": int(c_blks[-1].splitlines()[0]),
            "count": len(c_blks),
            "en_path": str(c_en),
            "compact_path": str(work_base / f"chunk{cid}_compact.txt"),
            "pt_path": str(work_base / f"chunk{cid}.pt-BR.srt"),
            "build_path": str(work_base / f"build_chunk{cid}.py"),
            "review_path": str(work_base / f"review_chunk{cid}.txt"),
            "fixes_path": str(work_base / f"fixes_chunk{cid}.json"),
        })

    # ==========================================================================
    # FASE 2: TRADUÇÃO PARALELA (4x uzak-sehir-translator)
    # ==========================================================================
    phase(f"Ep {ep} — Fase 2: Tradução Paralela (4 agentes)")

    def make_translator(m):
        prompt = f"""Traduza o Chunk {m['cid']} (blocos #{m['first_id']} a #{m['last_id']}, total de {m['count']} blocos) de Uzak Şehir Episódio {ep} para PT-BR dramático.

Arquivos de entrada:
- Compacto (com contexto anterior): `{m['compact_path']}`
- SRT original com timestamps: `{m['en_path']}`

Atenção extra:
- Se a legenda EN tiver nomes corrompidos pelo tradutor automático (ex.: 'Lealdade'->Sadakat, 'Rocha'->Kaya, 'Mar'->Deniz, 'Ferro'->Demir, 'Universo/Can'->Cihan, 'Falcão'->Şahin, 'Pacote'->Pakize, 'Bora'->Boran), corrija já na tradução pelo contexto da série!
- Preserve 100% da paridade 1:1 de IDs/timestamps, quebras de linha reais (`\\n`, nunca ` / ` ou `\\N`), tags `<i>...</i>` e hifens `- `.

Saída obrigatória:
1. Leia `{m['compact_path']}` completamente.
2. Crie o script `{m['build_path']}` contendo o dicionário `translations` com TODOS os {m['count']} blocos (#{m['first_id']} a #{m['last_id']}), usando os timestamps exatos de `{m['en_path']}`, e execute-o para gerar `{m['pt_path']}`.
3. Valide que `{m['pt_path']}` tem exatamente {m['count']} blocos sem nenhum ID faltando.
4. Retorne o JSON no finish."""
        return agent(
            prompt=prompt,
            schema=translate_schema,
            role=f"Ep{ep} Tradutor Chunk {m['cid']}",
            type_name="uzak-sehir-translator",
        )

    trans_results = await parallel(chunks_meta, make_translator)
    log(f"Ep {ep} Tradução concluída: {[(r['chunk_id'], r['blocks_written']) for r in trans_results]}")

    # ==========================================================================
    # FASE 3: DOUBLE-CHECK 4 PILARES (4x uzak-sehir-reviewer)
    # ==========================================================================
    phase(f"Ep {ep} — Fase 3: Double-Check 4 Pilares (4 revisores)")

    subprocess.run(
        ["python3", str(MEDIA_DIR / "workflows/uzak_cli.py"), "make-review", str(ep)],
        check=True,
    )

    def make_reviewer(m):
        prompt = f"""Faça o DOUBLE-CHECK obrigatório (4 pilares) cena a cena do Chunk {m['cid']} (blocos #{m['first_id']} a #{m['last_id']}) de Uzak Şehir Episódio {ep}.

Leia integralmente `{m['review_path']}` (EN e PT lado a lado) e aplique os 4 pilares obrigatórios:
1. **GÊNERO (inclusive erros herdados do inglês!):** Rastreie [Falante -> Ouvinte] em cada cena. Nunca confie cegamente em he/she/him/her do EN (turco 'o' é neutro). Valide cada obrigado/obrigada, bem-vindo/bem-vinda, querido/querida, pronto/pronta, sozinho/sozinha, preocupado/preocupada, mesmo/mesma, ele/ela, o/a e plural misto (vocês dois).
2. **CONCORDÂNCIA, NOMES & VOCATIVOS:** Corrija nomes corrompidos pelo ASR/MT (Sadakat/Lealdade, Kaya/Rocha, Deniz/Mar, Cihan/Can/Universo, Demir/Ferro, Şahin/Falcão, Boran/Bora, Alya/Ali), concordância de número/pessoa/sujeito e vocativos invertidos turcos (annem -> meu filho/meu amor; babaannem -> meu netinho).
3. **PALAVRAS SOLTAS EM TURCO & CENSURA:** Elimine 100% de termos turcos residuais e remova todos os asteriscos '***' usando PT-BR natural.
4. **SINCRONIA / ALINHAMENTO 1:1:** Confirme que cada #ID traduz EXATAMENTE o seu EN: correspondente (sem deslocar, duplicar ou omitir falas). Use '\\n' real (nunca ' / ' ou '\\N') e preserve <i>...</i> e hifens '- '.

Salve o JSON apenas com os blocos corrigidos em `{m['fixes_path']}` (formato `{{"123": "Linha 1\\nLinha 2"}}`; se não houver erros, salve `{{}}`).
Retorne o resumo no finish."""
        return agent(
            prompt=prompt,
            schema=review_schema,
            role=f"Ep{ep} Double-Check Chunk {m['cid']}",
            type_name="uzak-sehir-reviewer",
        )

    rev_results = await parallel(chunks_meta, make_reviewer)
    log(f"Ep {ep} Double-Check concluído: {[(r['chunk_id'], r['fixes_count'], r['gender_fixes']) for r in rev_results]}")

    # ==========================================================================
    # FASE 4: CONSOLIDAÇÃO, SANITIZAÇÃO, LINTER, .ASS E ENTREGA (LOCAL + FTP + FIRE TV)
    # ==========================================================================
    phase(f"Ep {ep} — Fase 4: Consolidação, Linter e Entrega")

    lan_ok = False
    if distribute:
        try:
            s = socket.create_connection(("192.168.0.1", 21), timeout=3)
            s.close()
            lan_ok = True
        except Exception:
            lan_ok = False

    cmd = ["python3", str(MEDIA_DIR / "workflows/uzak_cli.py"), "finalize", str(ep), "--season", season]
    if not (distribute and lan_ok):
        cmd.append("--no-distribute")
    fin = subprocess.run(cmd, capture_output=True, text=True, check=True)
    log(fin.stdout.strip())

    if distribute and not lan_ok:
        local_dir = Path("/sdcard/Download/Longe Demais")
        local_dir.mkdir(parents=True, exist_ok=True)
        for fn in [f"{stem}.pt-BR.srt", f"{stem}.ass", f"{stem}.com_orador.pt-BR.srt", f"{stem}.com_orador.ass"]:
            shutil.copy2(work_base / fn, local_dir / fn)
        log(f"Ep {ep}: salvo localmente em {local_dir} (FTP/Fire TV inacessível no momento).")

    return {
        "episode": ep,
        "total_blocks": total_blocks,
        "qa_fixes": sum(r["fixes_count"] for r in rev_results),
        "gender_fixes": sum(r["gender_fixes"] for r in rev_results),
        "distributed_lan": distribute and lan_ok,
    }


results = await pipeline(episodes, process_episode)
print(json.dumps(results, ensure_ascii=False, indent=2))
