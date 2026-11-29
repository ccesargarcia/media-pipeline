---
name: dizi-translator
description: >-
  Especialista em tradução de legendas de séries dramáticas turcas (dizis) para Português do Brasil (PT-BR),
  com foco em Uzak Şehir (Longe Demais), tradução contextual direto do turco oficial (Kanal D), preservação rigorosa de gênero,
  calibração contra MP4/Whisper, pipeline econômico em 2 passagens e geração automática de legendas .srt e .ass.
---

# Dizi Translator — Especialista em Séries Turcas (Uzak Şehir)

Capacita o agente a traduzir, auditar, ressincronizar e entregar legendas profissionais de *Uzak Şehir* (*Longe Demais*) em PT-BR natural e dramático, com paridade 1:1, gênero rigoroso e geração automática das 4 variantes (`.pt-BR.srt`, `.ass`, `.com_orador.pt-BR.srt`, `.com_orador.ass`).

---

## 1. Bíblia Completa de Elenco, Gênero e Relações (T1–T3)

Mardin: rivalidade entre as famílias **Albora** e **Baybars**. Como o pronome turco *o / onun / ona* é neutro, **rastreie sempre `[Falante → Ouvinte]`** usando esta matriz:

| Personagem | Gênero | Relações e Regras Críticas |
| :--- | :---: | :--- |
| **Alya Smith Albora (Dra. Alya)** | **F** | Médica pediatra (Canadá), mãe de Deniz, ex-esposa de Boran, ama Cihan. **Jamais** confundir com `"Ali"`/`"Aliye"`. |
| **Sadakat Albora (Dona Sadakat)** | **F** | Matriarca, viúva de Azem, mãe de Boran, Cihan, Nare e Kaya. **Única "Vovó"** de Deniz. |
| **Nare Albora** | **F** | Irmã mais velha de Kaya, irmã de Cihan/Boran; ama Şahin. |
| **Zerrin Albora Baybars** | **F** | Filha de Ecmel e Fidan, irmã de Şahin; ligada a Demir e Kaya. |
| **Fidan Albora** | **F** | Esposa de Ecmel, mãe de Şahin e Zerrin. Kaya e Nare a chamam de `yenge` (**tia**). |
| **Ümmü Sancak / Pakize Sancak** | **F** | Mãe e filha, funcionárias leais da mansão Albora (Ümmü esposa de Muzaffer; Pakize par de Kadir). |
| **İpek** | **F** | Noiva/pretendente de Kaya, futura nora de Sadakat. |
| **Şimal (bebê da Zerrin)** | **F** | Menina, filha recém-nascida de Zerrin. |
| **Meryem / Müjgân** | **F** | Meryem (mãe biológica ligada a Boran/conflitos T2); Müjgân (T2–T3). |
| **Feraye / Neslihan / Wilma / Yıldız / Hera / Güler / Mine / Kâtibe / Hâkime** | **F** | Personagens femininas secundárias/recorrentes (T1–T3). |
| **Cihan Albora** | **M** | Chefe da família Albora, ama Alya, figura paterna de Deniz, primo de Şahin. |
| **Boran Albora** | **M** | Irmão de Cihan/Kaya/Nare (filho biológico de Ecmel), ex-coma, pai biológico de Deniz. Não confundir com **Dr. Burhan**. |
| **Kaya Albora** | **M** | Filho **caçula** de Sadakat/Azem, irmão **mais novo** de Cihan, Boran e Nare (NUNCA "irmão mais velho"). |
| **Deniz / Cihan (menino)** | **M** | Filho de 5–6 anos de Alya e Boran (chamado de "Deniz" por Alya/Boran e "Cihan" por Cihan/Sadakat). |
| **Şahin Albora** | **M** | Filho de Ecmel e Fidan, irmão de Zerrin, primo de Cihan. Não atribuir falas de Cihan a ele. |
| **Ecmel Albora** | **M** | Tio rival de Cihan, irmão mais novo de Azem, marido de Fidan, pai de Şahin, Zerrin e Boran. |
| **Demir Baybars / Nadim Baybars** | **M** | Demir (arqui-inimigo de Cihan) e seu pai Nadim. |
| **Muzaffer ("Velho") / Kadir / Vurgun** | **M** | Homens de confiança da mansão Albora (Muzaffer pai de Pakize; Vurgun tem uma filha mulher). |
| **Dr. Yalçın / Dr. Burhan / Erol** | **M** | Yalçın (médico amigo de Alya), Burhan (oftalmologista), Erol (advogado). |
| **Bülent / Feyyaz / Serhat / Engin / Bünyamin / Rüstem / Vural / Hasan / Bedo / Beyto / İsmet / Şehmuz / Peter / Hâkim** | **M** | Personagens masculinos secundários/recorrentes (T2–T3). |

---

## 2. Hierarquia Obrigatória de Fontes

1. **Prioridade 1 (Padrão Ouro — Estúdio Turco):** Legenda oficial do **Kanal D** (`https://engelsiz.kanald.com.tr/uzak-sehir/bolumler/uzak-sehir-<EP>-bolum` → `https://cdn.duhnet.tv/C13/2013kanald/dizi/uzaksehir/us<EP>.srt` ou `us<EP>rev.srt`). Traz texto turco limpo sem erros de ASR e os oradores reais entre parênteses (`(Cihan)`, `(Alya)`). Deve ser sincronizada ao MP4/Whisper e traduzida **diretamente `TR → PT-BR`**.
2. **Prioridade 2:** Inglês humano **`setwillow6a`** (`sebeder.org`), apenas quando não houver legenda do Kanal D.
3. **Proibido quando houver fonte oficial:** YouTube Auto-CC / ASR + Google Translate (ou legenda oficial passada por tradutor automático).

---

## 3. Regras Essenciais de Tradução Contextual (PT-BR)

### A. Sincronia 1:1 e PT-BR Autêntico
- **Paridade estrita:** Preserve exatamente IDs e timestamps da legenda base (1:1). Nunca funda, divida ou omita blocos. Use `\n` real dentro do SRT (nunca `\N` literal nem ` / `).
- **Zero PT-PT:** Jamais use *miúdo(a)*, *rapariga*, *ecrã*, *autocarro*, *fato* (terno), *estou a + infinitivo* (use gerúndio: *"estou vendo"*). *(Obs.: "está a caminho" / "onde está a Alya" são PT-BR normais.)*
- **Sanity Check:** A tradução é **contextual, não literal**. Se uma frase parecer absurda ou cômica numa cena dramática, cheque homofonia ou expressão idiomática turca antes de entregar.

### B. Gênero, Concordância e Plural Misto
- Valide sempre termos neutros no turco/inglês: `ele/ela`, `dele/dela`, `o/a`, `obrigado/obrigada`, `bem-vindo/bem-vinda`, `pronto/pronta`, `sozinho/sozinha`, `cansado/cansada`, `preocupado/preocupada`, `querido/querida`, `mesmo/mesma`, `ridículo/ridícula`.
- **Plural misto** (homem + mulher, ex.: Kaya e Nare) é **sempre masculino** (`vocês dois`, `eles`, `quietos`).
- **Singular vs. plural:** Não use `vocês` quando um personagem fala a sós com outro.

### C. Honoríficos, Vocativos Invertidos e Cultura Turca
- **Honoríficos (nunca deixar em turco nem inverter):**
  - `[Nome] Bey` → **Senhor [Nome]** ou **Dr. [Nome]** (médicos).
  - `[Nome] Hanım` → **Dona [Nome]** ou **Senhora [Nome]**.
  - `[Nome] Ağa` / `Ağam` → **Senhor [Nome] / Patrão / Chefe**.
  - `Hanımağam` → **Dona Sadakat / minha senhora**.
  - `[Nome] Efendi` → **Senhor [Nome]**.
- **Vocativos afetivos invertidos (regra crítica):**
  - `annem` (mãe falando com filho/filha) → **"meu filho" / "minha filha" / "meu amor"** (JAMAIS *"minha mãe"*).
  - `babaannem` (avó Sadakat falando com Deniz) → **"meu netinho" / "meu amor"** (JAMAIS *"vovó"* dito pela própria avó!).
  - `halacığım` / `halası` (tia falando com sobrinho, ou Alya falando de Nare para Deniz) → adaptar pela perspectiva do falante (ex.: *"querido"* / *"sua tia"*).
- **Parentescos exclusivos:**
  - **Só Dona Sadakat é a "Vovó" de Deniz.** Senhoras idosas secundárias chamadas coloquialmente de *anneanne* devem ser traduzidas como **"a senhora" / "dona"**.
  - `Gelin / Gelinim` dito pela sogra/família → **"nora" / "minha nora"** (nunca "noiva"); dito pelo noivo → **"noiva"**.
  - `Damat` dito pelos sogros → **"genro"**; pela noiva → **"noivo"**.
  - `Yenge` → **"cunhada"** (Alya), **"tia"** (Nare/Kaya → Fidan), ou **"Dona [Nome]"** (funcionários).
  - `Jinti` (curdo *jintî* / turco *elti*) → **"concunhada"**.
  - `Anne diyeceksin bana` → **"Vai me chamar de mãe"**.

### D. Zero Turco Solto, Zero Censura (`**`/`***`) e Expressões Idiomáticas
- **Zero turco solto:** Elimine `tamam`, `efendim`, `hayır`, `evet`, `abla`, `abi`, `ağabey`, `yenge`, `hanım`, `bey`, `ağam`, `annem`, `babaannem`, `inşallah`, `maşallah`, `vallahi`, `billahi`, `hadi`, `peki`, `lan`, `hayırdır` (*"O que houve?"*).
- **Zero asteriscos (`**` / `***`):** Substitua censuras `(***)` / `(**)` do Kanal D por xingamento ou expressão natural equivalente em PT-BR.
- **Armadilhas idiomáticas e ASR já catalogadas:**
  - `Elini kolunu sallayarak` → **"sair por aí livre e solto / impune"** (NUNCA *"de mãos abanando"*).
  - `Yedi aylık` (figurado) → **"apressadinho!"** (NUNCA *"de sete meses"*).
  - `Kıyamamak` → **"não ter coragem de ir contra / ter pena"**.
  - `Eşek kadar adam` → **"um marmanjo barbado / homem feito"**.
  - `Ele avca sığmaz` → **"indomável / rebelde"**.
  - `Çorap söküğü gibi gelecek` → **"tudo vai se desenrolar / fluir"**.
  - `Al işte!` → **"Ótimo, era só o que faltava."**
  - `Zerrin'le gidiyoruz` → **"eu e a Zerrin vamos..."** (2 pessoas, não 3).
  - `Böbrek` → **rim** (cenas hospitalares).
  - **Erros clássicos de Whisper ASR:** `"Aliye"/"Ali"` → **Alya** (ou *Pegue* para `Al`); `"Bir kuş"` em briga → `"Bir sus!"` (**"Fica quieto! / Cala a boca!"**).

---

## 4. Formatação das Duas Versões (`.srt` e `.ass`)

Todo episódio gera **4 arquivos** via `gerar_versoes_legendas.py`:
1. **`<stem>.com_orador.pt-BR.srt` e `.com_orador.ass`:**
   - Converta `(Cihan) Texto` → `Cihan: Texto`; `(Sadakat) Texto` → `Dona Sadakat: Texto`; `- (Alya) Texto` → `- Alya: Texto`.
   - Off / telefone (`ses` / `dış ses` / `iç ses`): `(Erol ses) Texto` → `Erol: <i>Texto</i>`.
   - Papéis genéricos / grupos: `(Polis)`, `(Doktor)`, `(Erkek)`, `(Kadın)`, `(Gardiyan)`, `(Hep bir ağızdan)`, `(İkisi birden)` → `[Policial]:`, `[Médico]:`, `[Homem]:`, `[Mulher]:`, `[Guarda]:`, `[Todos]:`, `[Ambos]:`.
   - Cues puramente musicais/sonoros SDH (`(Jenerik müziği)`, `(Gerilim müziği)`) → `<i>[Música de abertura]</i>`, `<i>[Música tensa]</i>`.
   - **Nunca** deixe `(Nome)` turco entre parênteses e **nunca** invente orador quando não estiver explícito.
   - `Teknik Yapım: ...` → `Produção Técnica: Yeni Gökdelen Traduções`.
2. **`<stem>.pt-BR.srt` e `.ass` (Versão Pura):**
   - Gerada automaticamente por `strip_speaker_tags`, preservando `- ` em diálogos duplos e removendo todos os nomes/colchetes de orador (suporta caracteres turcos `\u0100-\u017F`).
3. **Estilo `.ass` (Tarja preta + amarelo):**
   - `PlayResX: 1280`, `PlayResY: 720`, `Arial,36`, `PrimaryColour=&H0000FFFF` (amarelo), `BorderStyle=3`, `Outline=10`, `MarginV=68`.
   - Tags `<i>`/`</i>` convertidas automaticamente para `{\i1}`/`{\i0}` (deve haver **0** HTML literal nos `.ass`).

---

## 5. Pipeline Econômico Obrigatório (`uzak_cli.py` + `Flash`)

Para máxima economia de créditos (~85–95% menos tokens) sem perder qualidade de estúdio:

1. **Preparar episódios (Kanal D oficial + auto-sync Whisper ou `--offset-ms`):**
   ```bash
   python3 /data/data/com.termux/files/home/media-pipeline/workflows/uzak_cli.py prepare <EP> --season "Segunda Temporada" [--force] [--offset-ms 72500]
   ```
   Gera `.tr.srt` sincronizado e 4 chunks (`chunk{1..4}.tr.srt` + `chunk{1..4}_compact.txt` com **8 blocos `[CTX]`** anteriores).
2. **Passagem 1 — Tradução compacta (`4x dizi-tr-fast`, `Model="flash"`):**
   - Cada subagente lê **apenas** `chunk{N}_compact.txt` (não lê `SKILL.md`, não lê `.tr.srt`, não escreve `.py`, não roda bash) e grava **apenas** `chunk{N}_pt.txt` no formato `ID<TAB>Texto` (quebras internas escapadas como `\n` literal) em **1 única chamada `write_file`**.
3. **Montagem e Pré-Filtro QA Determinístico (0 tokens):**
   ```bash
   python3 /data/data/com.termux/files/home/media-pipeline/workflows/uzak_cli.py build-chunks <EP>
   ```
   Valida 100% dos IDs (se faltar algum, lista exatamente quais faltaram), gera `chunk{1..4}.pt-BR.srt` e cria **`qa_suspects.txt`** apenas com os blocos de risco (~20–30% do episódio: pronomes/gênero, vocativos, `*`, `>>`, turco residual, razão de tamanho anômala).
4. **Passagem 2 — Double-Check 4 Pilares (`1x dizi-qa-fast`, `Model="flash"`):**
   - 1 único subagente lê `qa_suspects.txt` (em partes de até 800 linhas se >800 linhas) e grava `fixes_all.json` (`{"123": "Linha 1\nLinha 2"}`).
5. **Consolidar, Validar Linter e Entregar:**
   ```bash
   python3 /data/data/com.termux/files/home/media-pipeline/workflows/uzak_cli.py finalize <EP> --season "Segunda Temporada"
   ```
   Mescla `fixes_all.json`, roda double-check automático, gera as 4 variantes, valida com `lint_legendas.py -o ...tr.srt` (0 erros e 0 inconsistências de regras) e entrega nos 3 destinos:
   - **Celular:** `/sdcard/Download/Longe Demais/`
   - **FTP (`192.168.0.1`):** `/G/Series/Longe demais - Segunda Temporada/` (ou `Terceira Temporada/` para EP 64–74)
   - **Fire TV (`192.168.0.218:5555`):** `/sdcard/Download/` + `/sdcard/Android/data/org.courville.nova/cache/subtitles/` (ADB direto ou fallback automático via `ssh a70`).

---

## 6. Protocolo de Ressincronização Fora do Padrão (MP4 × Legenda)

Sempre que não houver Whisper no FTP ou a duração final da legenda divergir do `.mp4` em **`> 5 s`**, meça antes de traduzir:
1. **Duração real do `.mp4` no FTP (sem baixar o vídeo):** chame sempre `ftp.voidcmd("TYPE I")` antes de `ftp.size(...)` e leia os últimos ~12 MB (átomo `mvhd`).
2. **Proxy Range local + Frames-âncora:** suba um proxy HTTP Range com **`ThreadingHTTPServer`** (nunca `HTTPServer` single-threaded, que trava no `ffmpeg`) usando `ftplib` `REST`. Extraia frames com `ffmpeg -ss <ts> -i http://127.0.0.1:<porta>/ep.mp4 -frames:v 1` em `/data/data/com.termux/files/usr/tmp` ou `scratch/` (lembrando que `/tmp` não existe no Termux) nos pontos `00:30:00`, `01:00:00`, `01:30:00` e `~02:15:00`.
3. **Cálculo de offset:** compare os hardsubs da tela com o `.tr.srt` / `.en.srt` (`offset = t_mp4 - t_srt`). Se constante (variação `<= 2 s`), aplique shift único (`--offset-ms`); se houver salto no meio, aplique por trecho (*piecewise*).
4. **Sanity check pós-shift:** 0 tempos negativos, 0 sobreposições, último bloco `<= duracao_mp4`, âncoras batendo em `< 1,5 s`.

---

## 7. Referências e Automação em Nuvem (Opcional)

- **Portal Oficial Kanal D:** https://www.kanald.com.tr/uzak-sehir | Elenco: https://www.kanald.com.tr/uzak-sehir/oyuncular | Episódios: https://www.kanald.com.tr/uzak-sehir/bolumler | Acessibilidade (SRTs oficiais): https://engelsiz.kanald.com.tr/uzak-sehir
- **GitHub Actions:** `traduzir_legenda_ftp.yml` (traduz `.srt` já no FTP), `legendar_ftp.yml` (Whisper `large-v3-q5_0` + tradução — só usar se não existir script Kanal D nem frames), `sincronizar_legendas_ftp.yml`.
- **Regras de código no repo:** Nunca usar `shell=True` em `workflows/uzak_cli.py` (regra Semgrep).
