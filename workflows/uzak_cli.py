#!/usr/bin/env python3
"""
CLI auxiliar universal (funciona no Codex CLI, Antigravity ou terminal)
para o pipeline em 2 passagens de Uzak Şehir (Longe Demais).

Subcomandos:
  prepare <ep>      Prepara work_uzak_sehir/ep<ep>/ com 4 chunks + contexto anterior
  make-review <ep>  Gera review_chunk1..4.txt (EN vs PT lado a lado) para QA
  finalize <ep>     Aplica fixes_chunk*.json, gera .srt/.ass, valida linter e distribui
"""
import argparse
import difflib
import ftplib
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

MEDIA_DIR = Path(__file__).resolve().parent.parent
if str(MEDIA_DIR) not in sys.path:
    sys.path.insert(0, str(MEDIA_DIR))

from ftp_transport import VALID_FTP_MODES, connect_ftp

FTP_HOST = "192.168.0.1"
FTP_USER = "admin"
FTP_PASS = "63274c0954"


def _connect_ftp_cli(args, timeout: float = 15.0):
    return connect_ftp(
        host=os.environ.get("FTP_HOST") or FTP_HOST,
        port=int(os.environ.get("FTP_PORT") or 21),
        user=os.environ.get("FTP_USER") or FTP_USER,
        password=os.environ.get("FTP_PASSWORD") or FTP_PASS,
        mode=getattr(args, "ftp_mode", "auto"),
        proxy_url=getattr(args, "tailscale_proxy", ""),
        timeout=timeout,
    )


def _split_srt_blocks(text: str) -> list[str]:
    norm = text.strip().replace("\r\n", "\n")
    return [b.strip() for b in re.split(r"\n\s*\n", norm) if b.strip()]


def _ts_to_ms(ts: str) -> int:
    h, m, rest = ts.strip().replace(".", ",").split(":")
    s, ms = rest.split(",")
    return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(ms)


def _ms_to_ts(ms: int) -> str:
    ms = max(0, int(ms))
    h = ms // 3600000
    ms %= 3600000
    m = ms // 60000
    ms %= 60000
    s = ms // 1000
    ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _clean_match_text(lines: list[str]) -> str:
    joined = " ".join(l.strip() for l in lines)
    joined = re.sub(r"\([^)]+\)", "", joined)
    return re.sub(r"[^\w\s]", "", joined.lower()).strip()


def fetch_tr_srt_kanald(ep: int):
    """Busca e baixa a legenda oficial turca de estúdio no portal do Kanal D."""
    candidate_urls = []
    page_url = f"https://engelsiz.kanald.com.tr/uzak-sehir/bolumler/uzak-sehir-{ep}-bolum"
    try:
        req = urllib.request.Request(page_url, headers={"User-Agent": "Mozilla/5.0"})
        html = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", errors="ignore")
        for u in re.findall(r'https?://[^\s"\'<>]+\.srt', html, re.I):
            if u not in candidate_urls:
                candidate_urls.append(u)
    except Exception:
        pass

    for fallback in (
        f"https://cdn.duhnet.tv/C13/2013kanald/dizi/uzaksehir/us{ep}rev.srt",
        f"https://cdn.duhnet.tv/C13/2013kanald/dizi/uzaksehir/us{ep}.srt",
    ):
        if fallback not in candidate_urls:
            candidate_urls.append(fallback)

    for srt_url in candidate_urls:
        try:
            raw = urllib.request.urlopen(
                urllib.request.Request(srt_url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20
            ).read()
            try:
                data = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                data = raw.decode("cp1254", errors="replace")
            blocks = _split_srt_blocks(data)
            if len(blocks) < 500:
                continue
            clean_text = "\n\n".join(blocks) + "\n"
            return clean_text, srt_url, len(blocks)
        except Exception:
            continue
    return None


def autosync_tr_srt_against_whisper(tr_text: str, whisper_text: str):
    """Mede o offset entre a legenda oficial Kanal D e o Whisper do MP4 via âncoras de alta similaridade."""
    tr_blocks = _split_srt_blocks(tr_text)
    wh_blocks = _split_srt_blocks(whisper_text)

    wh_parsed = []
    for b in wh_blocks:
        ls = b.splitlines()
        if len(ls) >= 3 and "-->" in ls[1]:
            ws = _ts_to_ms(ls[1].split("-->")[0]) / 1000.0
            wc = _clean_match_text(ls[2:])
            if len(wc) >= 15:
                wh_parsed.append((ws, wc))

    offsets = []
    for b in tr_blocks:
        ls = b.splitlines()
        if len(ls) < 3 or "-->" not in ls[1]:
            continue
        kc = _clean_match_text(ls[2:])
        if len(kc) < 22:
            continue
        ks = _ts_to_ms(ls[1].split("-->")[0]) / 1000.0
        best = None
        for ws, wc in wh_parsed:
            diff = ws - ks
            if not (-100.0 <= diff <= 150.0):
                continue
            r = difflib.SequenceMatcher(None, kc, wc).ratio()
            if r >= 0.90 and (best is None or r > best[0]):
                best = (r, diff)
        if best:
            offsets.append(best[1])

    if len(offsets) < 20:
        return tr_text, 0.0, len(offsets)

    med_s = statistics.median(offsets)
    shift_ms = round(med_s * 1000)
    if abs(shift_ms) <= 1000:
        return tr_text, 0.0, len(offsets)

    shifted_blocks = []
    for i, b in enumerate(tr_blocks, 1):
        ls = b.splitlines()
        if len(ls) >= 3 and "-->" in ls[1]:
            s_raw, e_raw = ls[1].split("-->")
            s_ms = max(0, _ts_to_ms(s_raw) + shift_ms)
            e_ms = max(s_ms + 200, _ts_to_ms(e_raw) + shift_ms)
            shifted_blocks.append(f"{i}\n{_ms_to_ts(s_ms)} --> {_ms_to_ts(e_ms)}\n" + "\n".join(ls[2:]))
        else:
            shifted_blocks.append(b)
    return "\n\n".join(shifted_blocks) + "\n", med_s, len(offsets)


def _get_source_srt(work: Path, stem: str) -> tuple[Path, str]:
    tr_srt = work / f"{stem}.tr.srt"
    if tr_srt.exists() and tr_srt.stat().st_size > 0:
        return tr_srt, "TR"
    en_srt = work / f"{stem}.en.srt"
    return en_srt, "EN"


def fetch_en_srt_subtitlecat(ep: int):
    """Busca e baixa automaticamente a melhor legenda .en.srt no SubtitleCat (prioriza setwillow6a/sebeder)."""
    queries = [f"Uzak+Sehir+{ep}", f"Uzak+Sehir+{ep}.+Bolum"]
    candidate_pages = []
    seen = set()
    for q in queries:
        url = f"https://www.subtitlecat.com/index.php?search={q}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            html = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", errors="ignore")
        except Exception:
            continue
        for href, title in re.findall(r'href="(subs/[^"]+)"[^>]*>([^<]+)<', html):
            if href in seen:
                continue
            if re.search(rf"(?<!\d){ep}(?!\d)", title) and "uzak" in title.lower():
                seen.add(href)
                # Evita priorizar auto-generated se houver humana
                is_auto = "auto-generated" in title.lower()
                candidate_pages.append((is_auto, title, "https://www.subtitlecat.com/" + href))

    candidate_pages.sort(key=lambda x: x[0])
    best = None
    for is_auto, title, page_url in candidate_pages:
        try:
            req = urllib.request.Request(page_url, headers={"User-Agent": "Mozilla/5.0"})
            html = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", errors="ignore")
        except Exception:
            continue
        srts = re.findall(r'href="([^"]+\.srt)"', html)
        en_srts = [s for s in srts if s.lower().endswith("-en.srt") or s.lower().endswith("en.srt")]
        for s in en_srts:
            dl_url = "https://www.subtitlecat.com" + urllib.parse.quote(s) if s.startswith("/") else s
            try:
                data = urllib.request.urlopen(
                    urllib.request.Request(dl_url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20
                ).read().decode("utf-8-sig", errors="replace")
                blocks = [b.strip() for b in data.strip().replace("\r\n", "\n").split("\n\n") if b.strip()]
                if len(blocks) < 500:
                    continue
                is_official = ("setwillow6a" in data.lower()) or ("sebeder.org" in data.lower())
                clean_text = "\n\n".join(blocks) + "\n"
                if is_official:
                    return clean_text, s, len(blocks), True
                if best is None or (not is_auto and best[3] == "auto") or len(blocks) > best[2]:
                    best = (clean_text, s, len(blocks), "auto" if is_auto else "human")
            except Exception:
                continue
    return best


def get_work_dir(ep: int) -> Path:
    d = MEDIA_DIR / "work_uzak_sehir" / f"ep{ep}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _backup_existing_work(work: Path):
    backup_dir = work / "_backup_autocc"
    backup_dir.mkdir(exist_ok=True)
    moved = 0
    for item in list(work.iterdir()):
        if item.name == "_backup_autocc":
            continue
        dest = backup_dir / item.name
        if dest.exists():
            if dest.is_dir():
                shutil.rmtree(dest)
            else:
                dest.unlink()
        shutil.move(str(item), str(dest))
        moved += 1
    if moved:
        print(f"[BACKUP] {moved} item(ns) movido(s) para {backup_dir}")


def _fetch_whisper_ftp(args, stem: str, season: str) -> str | None:
    try:
        ftp, route = _connect_ftp_cli(args, timeout=15)
    except Exception as exc:
        print(f"[AVISO] Sem conexão ao FTP para auto-sync via Whisper ({exc}).")
        return None
    try:
        ftp.cwd(f"/G/Series/Longe demais - {season}")
        buf = bytearray()
        ftp.retrbinary(f"RETR {stem}.srt", buf.extend)
        print(f"[FTP/{route}] Referência Whisper {stem}.srt obtida ({len(buf)} bytes).")
        return buf.decode("utf-8-sig", errors="replace")
    except Exception as exc:
        print(f"[AVISO] Referência Whisper {stem}.srt não encontrada no FTP ({exc}).")
        return None
    finally:
        try:
            ftp.quit()
        except Exception:
            pass


def cmd_prepare(args):
    ep = args.episode
    season = args.season
    source_mode = getattr(args, "source", "auto")
    work = get_work_dir(ep)
    if getattr(args, "force", False):
        _backup_existing_work(work)

    stem = f"Uzak_Sehir_-_Episode_{ep:02d}"
    tr_srt = work / f"{stem}.tr.srt"
    en_srt = work / f"{stem}.en.srt"

    for p in (tr_srt, en_srt):
        if p.exists() and p.stat().st_size == 0:
            p.unlink()

    src_srt = None
    src_lang = None

    if source_mode in ("auto", "kanald"):
        if tr_srt.exists():
            src_srt, src_lang = tr_srt, "TR"
        else:
            kanald = fetch_tr_srt_kanald(ep)
            if kanald:
                clean_tr, src_url, blk_count = kanald
                (work / f"{stem}.kanald_raw.tr.srt").write_text(clean_tr, encoding="utf-8")
                print(f"[KANAL D] Baixado {src_url} ({blk_count} blocos)")
                manual_offset_ms = getattr(args, "offset_ms", None)
                if manual_offset_ms is not None:
                    tr_blocks = _split_srt_blocks(clean_tr)
                    shifted_blocks = []
                    for i, b in enumerate(tr_blocks, 1):
                        ls = b.splitlines()
                        if len(ls) >= 3 and "-->" in ls[1]:
                            s_raw, e_raw = ls[1].split("-->")
                            s_ms = max(0, _ts_to_ms(s_raw) + manual_offset_ms)
                            e_ms = max(s_ms + 200, _ts_to_ms(e_raw) + manual_offset_ms)
                            shifted_blocks.append(f"{i}\n{_ms_to_ts(s_ms)} --> {_ms_to_ts(e_ms)}\n" + "\n".join(ls[2:]))
                        else:
                            shifted_blocks.append(b)
                    print(f"[OFFSET-MANUAL] {manual_offset_ms / 1000.0:+.3f}s ({len(shifted_blocks)} blocos)")
                    tr_srt.write_text("\n\n".join(shifted_blocks) + "\n", encoding="utf-8")
                else:
                    whisper_txt = _fetch_whisper_ftp(args, stem, season)
                    if whisper_txt:
                        synced_txt, offset_s, n_anchors = autosync_tr_srt_against_whisper(clean_tr, whisper_txt)
                        if n_anchors >= 20 and abs(offset_s) > 1.0:
                            print(f"[AUTO-SYNC] Offset aplicado: {offset_s:+.3f}s ({n_anchors} âncoras Whisper sim>=0.90)")
                        elif n_anchors < 20:
                            print(f"[AVISO] Apenas {n_anchors} âncoras Whisper (<20) — valide o offset via frame do MP4 (Skill Seção F)!")
                        else:
                            print(f"[AUTO-SYNC] Sem deslocamento necessário ({offset_s:+.3f}s em {n_anchors} âncoras)")
                        tr_srt.write_text(synced_txt, encoding="utf-8")
                    else:
                        print("[AVISO] Whisper ref não disponível — valide o offset via frame do MP4 (Skill Seção F)!")
                        tr_srt.write_text(clean_tr, encoding="utf-8")
                src_srt, src_lang = tr_srt, "TR"
            elif source_mode == "kanald":
                sys.exit(f"Erro: legenda oficial do Kanal D não encontrada para o episódio {ep}.")

    if src_srt is None:
        if not en_srt.exists():
            candidates = list(Path("/data/data/com.termux/files/home/.gemini/antigravity-cli/brain").glob(f"*/scratch/en_backup/{stem}.en.srt"))
            candidates.append(MEDIA_DIR / "legendas_prontas" / f"{stem}.en.srt")
            found = next((p for p in candidates if p.exists() and p.stat().st_size > 0), None)
            if found:
                shutil.copy2(found, en_srt)
                print(f"[OK] Copiado de: {found}")
            else:
                ftp, route = _connect_ftp_cli(args, timeout=15)
                print(f"[FTP/{route}] Baixando {stem}.en.srt de /G/Series/Longe demais - {season}...")
                ftp.cwd(f"/G/Series/Longe demais - {season}")
                tmp_path = en_srt.with_suffix(".tmp")
                try:
                    with open(tmp_path, "wb") as fp:
                        ftp.retrbinary(f"RETR {stem}.en.srt", fp.write)
                    tmp_path.replace(en_srt)
                    print(f"[OK] Baixado do FTP ({route}): {en_srt}")
                except ftplib.error_perm as exc:
                    if tmp_path.exists():
                        tmp_path.unlink()
                    try:
                        ftp.quit()
                    except Exception:
                        pass
                    print(f"[AVISO] {stem}.en.srt não está no FTP ({exc}). Buscando automaticamente no SubtitleCat...")
                    fetched = fetch_en_srt_subtitlecat(ep)
                    if not fetched:
                        sys.exit(f"Erro: {stem}.en.srt não encontrado no FTP nem no SubtitleCat.")
                    clean_text, src_path, blk_count, quality = fetched
                    en_srt.write_text(clean_text, encoding="utf-8")
                    print(f"[WEB] Baixado do SubtitleCat: {src_path} ({blk_count} blocos, tipo={quality})")
                    try:
                        ftp_up, up_route = _connect_ftp_cli(args, timeout=15)
                        try:
                            ftp_up.cwd(f"/G/Series/Longe demais - {season}")
                            with open(en_srt, "rb") as fp:
                                ftp_up.storbinary(f"STOR {stem}.en.srt", fp)
                        finally:
                            try:
                                ftp_up.quit()
                            except Exception:
                                pass
                        print(f"[FTP/{up_route}] Backup de {stem}.en.srt salvo no FTP.")
                    except Exception as up_exc:
                        print(f"[AVISO] Não foi possível salvar backup no FTP: {up_exc}")
                else:
                    try:
                        ftp.quit()
                    except Exception:
                        pass
        src_srt, src_lang = en_srt, "EN"

    raw_blocks = _split_srt_blocks(src_srt.read_text(encoding="utf-8-sig"))
    total = len(raw_blocks)
    chunk_size = math.ceil(total / 4)
    ctx_window = 8 if src_lang == "TR" else 5
    chunk_ext = "tr.srt" if src_lang == "TR" else "en.srt"
    meta = []

    for cid in range(1, 5):
        s = (cid - 1) * chunk_size
        e = min(total, cid * chunk_size)
        if s >= total:
            break
        c_blocks = raw_blocks[s:e]
        first_id = int(c_blocks[0].splitlines()[0])
        last_id = int(c_blocks[-1].splitlines()[0])

        (work / f"chunk{cid}.{chunk_ext}").write_text("\n\n".join(c_blocks) + "\n", encoding="utf-8")

        compact = []
        if s > 0:
            compact.append("=== CONTEXTO ANTERIOR (APENAS REFERÊNCIA — NÃO TRADUZIR) ===")
            for pb in raw_blocks[max(0, s - ctx_window):s]:
                pl = pb.splitlines()
                compact.append(f"[CTX #{pl[0]}]: {' | '.join(pl[2:])}")
            compact.append("=== INÍCIO DO CHUNK PARA TRADUZIR ===")
        for b in c_blocks:
            bl = b.splitlines()
            compact.append(f"{bl[0]}: {' | '.join(bl[2:])}")

        (work / f"chunk{cid}_compact.txt").write_text("\n".join(compact) + "\n", encoding="utf-8")
        meta.append({"chunk": cid, "first_id": first_id, "last_id": last_id, "count": len(c_blocks)})

    print(json.dumps({
        "episode": ep,
        "source_lang": src_lang,
        "source_file": str(src_srt),
        "total_blocks": total,
        "work_dir": str(work),
        "chunks": meta,
    }, indent=2))


def cmd_make_review(args):
    ep = args.episode
    work = get_work_dir(ep)
    for cid in range(1, 5):
        tr_p = work / f"chunk{cid}.tr.srt"
        en_p = work / f"chunk{cid}.en.srt"
        src_p, src_lbl = (tr_p, "TR") if tr_p.exists() else (en_p, "EN")
        pt_p = work / f"chunk{cid}.pt-BR.srt"
        if not src_p.exists():
            continue
        if not pt_p.exists():
            sys.exit(f"Erro: arquivo traduzido não encontrado: {pt_p}")
        src_b = _split_srt_blocks(src_p.read_text(encoding="utf-8-sig"))
        pt_b = _split_srt_blocks(pt_p.read_text(encoding="utf-8-sig"))
        if len(src_b) != len(pt_b):
            sys.exit(f"Erro Chunk {cid}: {src_lbl}={len(src_b)} != PT={len(pt_b)}")
        lines = []
        for sb, pb in zip(src_b, pt_b):
            sl, pl = sb.splitlines(), pb.splitlines()
            lines.append(f"#{sl[0]}\n{src_lbl}: {' / '.join(sl[2:])}\nPT: {' / '.join(pl[2:])}")
        out = work / f"review_chunk{cid}.txt"
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"[OK] Gerado {out} ({len(src_b)} blocos, base={src_lbl})")


def sanitize_cue_text(text: str) -> str:
    r"""Normaliza quebras de linha (\N, ' / ') e travessões longos (—) vindos de revisões automáticas."""
    text = text.replace(r"\N", "\n")
    text = re.sub(r"\s+/\s+", "\n", text)
    text = re.sub(r"(?m)^—\s*", "- ", text)
    text = re.sub(r"\s+—\s+", "\n- ", text)
    clean_lines = [l.strip() for l in text.splitlines() if l.strip()]
    return "\n".join(clean_lines)


def cmd_build_chunks(args):
    ep = args.episode
    work = get_work_dir(ep)

    tr_gender_re = re.compile(
        r"\b(o|ona|onu|onun|ondan|babaannem|annem|anneanne|yenge|yengem|gelin|gelinim|abi|abla|hala|halası|halacığım|dayı|dayım|hanımağam)\b",
        re.I,
    )
    pt_risk_re = re.compile(
        r"\b(ele|ela|dele|dela|nele|nela|a ele|a ela|obrigado|obrigada|pronto|pronta|sozinho|sozinha|cansado|cansada|preocupado|preocupada|querido|querida|mesmo|mesma|ridículo|ridícula|culpado|culpada|assustado|assustada|vocês duas|minha mãe|vovó|irmão mais velho|miúdo|miúda|rapariga|ecrã|autocarro|tamam|efendim|hayır|evet|abla|abi|yenge|hanım|bey|ağam|annem|babaannem|inşallah|maşallah|vallahi|hadi|peki|lan)\b|estou a |está a |estão a |\*+|>>",
        re.I,
    )
    paren_re = re.compile(r"\([^)]+\)")

    suspect_lines = []
    suspect_count = 0
    missing_all = {}

    for cid in range(1, 5):
        tr_p = work / f"chunk{cid}.tr.srt"
        en_p = work / f"chunk{cid}.en.srt"
        src_p = tr_p if tr_p.exists() else en_p
        if not src_p.exists():
            continue
        pt_txt_p = work / f"chunk{cid}_pt.txt"
        if not pt_txt_p.exists():
            sys.exit(f"Erro: {pt_txt_p} não encontrado.")

        src_blocks = _split_srt_blocks(src_p.read_text(encoding="utf-8-sig"))
        parsed_pt = {}
        for line in pt_txt_p.read_text(encoding="utf-8-sig").splitlines():
            s = line.strip()
            if not s or s.startswith("===") or s.startswith("[CTX"):
                continue
            m = re.match(r"^(\d+)(?:\t|:\s*)(.+)$", s)
            if m:
                bid = int(m.group(1))
                txt = m.group(2).replace(r"\n", "\n")
                parsed_pt[bid] = sanitize_cue_text(txt)

        out_blocks = []
        missing = []
        chunk_pairs = []
        for b in src_blocks:
            ls = b.splitlines()
            bid = int(ls[0].strip())
            timing = ls[1].strip()
            src_txt = " ".join(ls[2:]).strip()
            if bid not in parsed_pt or not parsed_pt[bid]:
                missing.append(bid)
                continue
            pt_txt = parsed_pt[bid]
            out_blocks.append(f"{bid}\n{timing}\n{pt_txt}")
            chunk_pairs.append((bid, src_txt, pt_txt.replace("\n", " / ")))

        if missing:
            missing_all[cid] = missing
        else:
            (work / f"chunk{cid}.pt-BR.srt").write_text("\n\n".join(out_blocks) + "\n", encoding="utf-8")
            print(f"[BUILD] Chunk {cid}: {len(out_blocks)}/{len(src_blocks)} blocos -> chunk{cid}.pt-BR.srt")

            last_emitted_id = None
            for idx, (bid, src_txt, pt_flat) in enumerate(chunk_pairs):
                len_ratio = len(pt_flat) / max(1, len(src_txt))
                is_risk = (
                    bool(tr_gender_re.search(src_txt))
                    or bool(pt_risk_re.search(pt_flat))
                    or bool(paren_re.search(pt_flat))
                    or (len(src_txt) > 25 and (len_ratio < 0.50 or len_ratio > 2.10))
                )
                if is_risk:
                    suspect_count += 1
                    if idx > 0 and chunk_pairs[idx - 1][0] != last_emitted_id:
                        p_bid, p_src, p_pt = chunk_pairs[idx - 1]
                        suspect_lines.append(f"[CTX #{p_bid}] TR: {p_src} || PT: {p_pt}")
                    suspect_lines.append(f"#{bid}\nTR: {src_txt}\nPT: {pt_flat}")
                    last_emitted_id = bid

    if missing_all:
        sys.exit(f"Erro IDs faltando em ep{ep}: {missing_all}")

    qa_p = work / "qa_suspects.txt"
    qa_p.write_text("\n".join(suspect_lines) + "\n", encoding="utf-8")
    print(f"[QA-FILTER] {suspect_count} blocos de alto risco gravados em {qa_p.name} ({qa_p.stat().st_size} bytes)")


def cmd_finalize(args):
    ep = args.episode
    season = args.season
    work = get_work_dir(ep)
    stem = f"Uzak_Sehir_-_Episode_{ep:02d}"
    src_srt, src_lang = _get_source_srt(work, stem)
    if not src_srt.exists():
        sys.exit(f"Erro: arquivo base (.tr.srt ou .en.srt) não encontrado em {work}")

    src_blocks_raw = _split_srt_blocks(src_srt.read_text(encoding="utf-8-sig"))
    total_expected = len(src_blocks_raw)

    all_fixes = {}
    fix_paths = [work / f"fixes_chunk{cid}.json" for cid in range(1, 5)] + [work / "fixes_all.json"]
    for fp in fix_paths:
        if fp.exists():
            data = json.loads(fp.read_text(encoding="utf-8"))
            for k, v in data.items():
                all_fixes[int(k)] = v.strip()

    final_blocks = []
    sanitized_count = 0
    for cid in range(1, 5):
        pt_p = work / f"chunk{cid}.pt-BR.srt"
        if not pt_p.exists():
            continue
        for b in _split_srt_blocks(pt_p.read_text(encoding="utf-8-sig")):
            lines = b.splitlines()
            idx = int(lines[0])
            timing = lines[1]
            raw_text = all_fixes[idx] if idx in all_fixes else "\n".join(lines[2:])
            clean_text = sanitize_cue_text(raw_text)
            if clean_text != raw_text.strip():
                sanitized_count += 1
            final_blocks.append(f"{idx}\n{timing}\n{clean_text}")

    if len(final_blocks) != total_expected:
        sys.exit(f"Erro de paridade ({src_lang}): final={len(final_blocks)} != original={total_expected}")

    com_orador = work / f"{stem}.com_orador.pt-BR.srt"
    com_orador.write_text("\n\n".join(final_blocks) + "\n", encoding="utf-8")
    print(f"[OK] Mesclados {len(final_blocks)} blocos (base={src_lang} | {len(all_fixes)} correções QA | {sanitized_count} blocos sanitizados).")

    tr_leak_re = re.compile(r"\b(tamam|efendim|hayır|hayir|evet|abla|yenge|hanım|hanim|ağam|agam|annem|babaannem|vallahi|billahi|inşallah|insallah|maşallah|masallah|peki|lan)\b", re.I)
    paren_spk_re = re.compile(r"\((?:Cihan|Alya|Sadakat|Boran|Kaya|Ecmel|Fidan|Nare|Zerrin|Şahin|Demir|Erol|Deniz|Ümmü|Pakize|Kadir|Muzaffer|Polis|Garson|Kadın|Erkek|Müjgân|Feyyaz|Meryem|Serhat|Engin|Feraye|Neslihan|Wilma|Yıldız|Rüstem|Vural|Hasan|Şehmuz|Bünyamin|Hâkim|Hâkime|İsmet|Peter|Bedo|Beyto)\b")
    qa_alerts = []
    for sb, pb in zip(src_blocks_raw, final_blocks):
        sl, pl = sb.splitlines(), pb.splitlines()
        bid = sl[0]
        s_txt = " ".join(sl[2:])
        p_txt = " ".join(pl[2:])
        if tr_leak_re.search(p_txt):
            qa_alerts.append(f"#{bid} [TURCO]: {p_txt}")
        if re.search(r"\*\*+", p_txt):
            qa_alerts.append(f"#{bid} [CENSURA **]: {p_txt}")
        if paren_spk_re.search(p_txt):
            qa_alerts.append(f"#{bid} [TAG TURCA (...)]: {p_txt}")
        if ">>" in p_txt:
            qa_alerts.append(f"#{bid} [SETA >>]: {p_txt}")
        if len(s_txt) > 45 and len(p_txt) < len(s_txt) * 0.42:
            qa_alerts.append(f"#{bid} [POSSÍVEL SHIFT/OMISSÃO]: {src_lang}='{s_txt}' | PT='{p_txt}'")
    if qa_alerts:
        print(f"[DOUBLE-CHECK] ⚠️ {len(qa_alerts)} alerta(s) encontrado(s):")
        for a in qa_alerts[:15]:
            print(f"  - {a}")
    else:
        print("[DOUBLE-CHECK] ✅ 0 turco solto | 0 censuras **/*** | 0 tags (...) | 0 '>>' | 0 suspeitas de omissão.")

    subprocess.run(["python3", str(MEDIA_DIR / "gerar_versoes_legendas.py"), str(com_orador), stem, str(work)], check=True)

    pt_srt = work / f"{stem}.pt-BR.srt"
    lint_res = subprocess.run(
        ["python3", str(MEDIA_DIR / "lint_legendas.py"), "-o", str(src_srt), "--json", str(pt_srt)],
        capture_output=True, text=True, check=True,
    )
    lint_json = json.loads(lint_res.stdout)
    print(f"[LINT] valido={lint_json['valido']} | falas={lint_json['total_falas']} | erros={len(lint_json['erros'])} | inconsistencias={len(lint_json['inconsistencias_regras'])}")
    if not lint_json["valido"] or lint_json["erros"]:
        print("ERROS:", lint_json["erros"])
        sys.exit(1)

    if args.no_distribute:
        print("[SKIP] Distribuição ignorada (--no-distribute).")
        return

    deliverables = [
        work / f"{stem}.pt-BR.srt",
        work / f"{stem}.ass",
        work / f"{stem}.com_orador.pt-BR.srt",
        work / f"{stem}.com_orador.ass",
    ]

    local_dir = Path("/sdcard/Download/Longe Demais")
    local_dir.mkdir(parents=True, exist_ok=True)
    for f in deliverables:
        shutil.copy2(f, local_dir / f.name)
    print(f"[LOCAL] 4 arquivos copiados para {local_dir}")

    ftp, route = _connect_ftp_cli(args, timeout=20)
    try:
        ftp.cwd(f"/G/Series/Longe demais - {season}")
        ftp.voidcmd("TYPE I")
        for f in deliverables:
            with open(f, "rb") as fp:
                ftp.storbinary(f"STOR {f.name}", fp)
    finally:
        try:
            ftp.quit()
        except Exception:
            pass
    print(f"[FTP/{route}] 4 arquivos enviados para /G/Series/Longe demais - {season}")

    # 3. Fire TV: tenta ADB direto local (192.168.0.218:5555) primeiro; fallback para ssh a70
    firetv_addr = "192.168.0.218:5555"
    pushed_direct = False
    if shutil.which("adb"):
        try:
            subprocess.run(["adb", "connect", firetv_addr], capture_output=True, text=True, timeout=6)
            local_devs = subprocess.run(["adb", "devices"], capture_output=True, text=True, timeout=5).stdout
            if f"{firetv_addr}\tdevice" in local_devs:
                ok_cnt = 0
                for f in deliverables:
                    r1 = subprocess.run(["adb", "-s", firetv_addr, "push", str(f), "/sdcard/Download/"], capture_output=True, text=True)
                    r2 = subprocess.run(["adb", "-s", firetv_addr, "push", str(f), "/sdcard/Android/data/org.courville.nova/cache/subtitles/"], capture_output=True, text=True)
                    if r1.returncode == 0 and r2.returncode == 0:
                        ok_cnt += 1
                print(f"[FIRE TV] {ok_cnt}/4 arquivos enviados diretamente via ADB local ({firetv_addr}) -> Download + Nova cache")
                pushed_direct = ok_cnt == len(deliverables)
        except Exception as adb_exc:
            print(f"[FIRE TV] ADB direto indisponível ({adb_exc}); tentando fallback ssh a70...")

    if not pushed_direct:
        tmp_a70 = f"/data/data/com.termux/files/home/tmp_ep{ep}_push"
        subprocess.run(["ssh", "-o", "ConnectTimeout=10", "a70", "mkdir", "-p", tmp_a70], check=True)
        for f in deliverables:
            subprocess.run(["scp", "-q", str(f), f"a70:{tmp_a70}/{f.name}"], check=True)
        subprocess.run(["ssh", "-o", "ConnectTimeout=10", "a70", "adb", "connect", firetv_addr], capture_output=True, text=True, timeout=10)
        devs = subprocess.run(["ssh", "-o", "ConnectTimeout=10", "a70", "adb", "devices"], capture_output=True, text=True, timeout=8).stdout
        target_dev = "emulator-5554" if "emulator-5554\tdevice" in devs else firetv_addr
        ok_cnt = 0
        for f in deliverables:
            r1 = subprocess.run(["ssh", "-o", "ConnectTimeout=10", "a70", "adb", "-s", target_dev, "push", f"{tmp_a70}/{f.name}", "/sdcard/Download/"], capture_output=True, text=True)
            r2 = subprocess.run(["ssh", "-o", "ConnectTimeout=10", "a70", "adb", "-s", target_dev, "push", f"{tmp_a70}/{f.name}", "/sdcard/Android/data/org.courville.nova/cache/subtitles/"], capture_output=True, text=True)
            if r1.returncode == 0 and r2.returncode == 0:
                ok_cnt += 1
        subprocess.run(["ssh", "-o", "ConnectTimeout=10", "a70", "rm", "-rf", tmp_a70], check=True)
        print(f"[FIRE TV] {ok_cnt}/4 arquivos enviados via A70 ({target_dev}) -> Download + Nova cache")


def _add_ftp_args(parser):
    parser.add_argument(
        "--ftp-mode",
        choices=VALID_FTP_MODES,
        default="auto",
        help="Modo de transporte FTP (auto, lan, vpn, direct, tailscale)",
    )
    parser.add_argument(
        "--tailscale-proxy",
        default="",
        help="Proxy SOCKS5 do Tailscale (ex: socks5h://100.97.222.39:1080)",
    )


def main():
    p = argparse.ArgumentParser(description="CLI de tradução 2-pass para Uzak Şehir")
    sub = p.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("prepare")
    p1.add_argument("episode", type=int)
    p1.add_argument("--season", default="Segunda Temporada")
    p1.add_argument("--source", choices=("auto", "kanald", "en"), default="auto", help="Fonte base (auto prioriza Kanal D oficial)")
    p1.add_argument("--offset-ms", type=int, default=None, help="Deslocamento fixo em ms (pula busca de Whisper no FTP)")
    p1.add_argument("--force", action="store_true", help="Move arquivos antigos do episódio para _backup_autocc/ antes de preparar")
    _add_ftp_args(p1)
    p1.set_defaults(func=cmd_prepare)

    pb = sub.add_parser("build-chunks")
    pb.add_argument("episode", type=int)
    pb.set_defaults(func=cmd_build_chunks)

    p2 = sub.add_parser("make-review")
    p2.add_argument("episode", type=int)
    p2.set_defaults(func=cmd_make_review)

    p3 = sub.add_parser("finalize")
    p3.add_argument("episode", type=int)
    p3.add_argument("--season", default="Segunda Temporada")
    p3.add_argument("--no-distribute", action="store_true")
    _add_ftp_args(p3)
    p3.set_defaults(func=cmd_finalize)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
