"""Robô de agenda das páginas LLShop.

Lê uma pauta da semana (pauta/AAAA-MM-DD.json), monta os cards no visual das
páginas e cria um post na fila para cada card, com status "aprovado".
Quem aprova é o merge do pull request.

Uso:
    python gerador/llshop.py pauta/2026-11-02.json          # gera imagens e posts
    python gerador/llshop.py pauta/2026-11-02.json --previa # só as imagens, em previa/

Precisa do Playwright (pip install playwright && playwright install chromium).
"""
import html
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FONTES = Path(__file__).resolve().parent / "fontes"

PAGINAS = {
    "jogosnatela": {"cor": "#2FD17A", "promessa": "Os jogos do dia, todo dia de manhã, com horário e onde passa."},
    "esportesnatela": {"cor": "#4C9AFF", "promessa": "A agenda de todos os esportes: vôlei, basquete, atletismo, F1, lutas, tênis e mais."},
    "tudooqueestreia": {"cor": "#FF5A5F", "promessa": "Tudo o que estreia no cinema e no streaming, toda semana."},
    "lancamentosdegames": {"cor": "#A78BFA", "promessa": "Os lançamentos do dia e os jogos grátis antes de acabar o prazo."},
    "showsconfirmados": {"cor": "#FFB020", "promessa": "Os shows confirmados no Brasil, com data, cidade e pré-venda."},
}
BG, CARD, FG, MUTED, LINE = "#0F1115", "#181B21", "#F4F4F5", "#B4B8C0", "#2A2E36"



# Páginas cujos posts também vão para o TikTok como rascunho (pedido do Luiz em 06/11/2026).
TIKTOK_AUTO = {"jogosnatela", "tudooqueestreia"}

def e(s):
    return html.escape(str(s or ""), quote=False)


def fontes_css():
    regras = []
    for f in sorted(FONTES.glob("*.woff2")):
        familia = "Barlow Condensed" if "condensed" in f.name else "Barlow"
        peso = f.name.split("-")[-2]
        regras.append(f"@font-face{{font-family:'{familia}';font-weight:{peso};src:url('{f.as_uri()}') format('woff2')}}")
    return "\n".join(regras)


PROMESSA = {"txt": ""}   # preenchida só no 1º slide de cada post (config/promessas.json)


def promessa_de(conta):
    arq = RAIZ / "config" / "promessas.json"
    try:
        return json.loads(arq.read_text(encoding="utf-8")).get(conta, {})
    except (OSError, ValueError):
        return {}


def topo(conta, cor, pilula, cheia):
    estilo = (f"background: {cor}; color: {BG}" if cheia else f"border: 2px solid {cor}; color: {cor}")
    faixa = (f'<div style="margin-top: -8px; font-size: 26px; font-weight: 700; color: {cor}; letter-spacing: .02em">🔔 {e(PROMESSA["txt"])}</div>'
             if PROMESSA["txt"] else "")
    return faixa_topo(conta, cor, pilula, estilo) + faixa


def faixa_topo(conta, cor, pilula, estilo):
    return f'''<div style="display: flex; align-items: center; justify-content: space-between; gap: 24px">
<div style="display: flex; align-items: center; gap: 16px"><span style="width: 28px; height: 28px; border-radius: 6px; background: {cor}"></span><span style="font-weight: 600; font-size: 32px">@{conta}</span></div>
<span style="font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 32px; {estilo}; border-radius: 999px; padding: 6px 22px; white-space: nowrap">{e(pilula)}</span>
</div>'''


def rodape(fonte, cta):
    return f'''<div style="display: flex; justify-content: space-between; align-items: flex-end; gap: 24px; border-top: 2px solid {LINE}; padding-top: 22px; font-size: 28px; color: {MUTED}">
<span>{e(fonte)}</span>
<span style="white-space: nowrap; color: {FG}">{e(cta)}</span>
</div>'''


BANCO = RAIZ / "fotos" / "banco"


def foto_info(nome):
    """Dados da foto do banco (fotos/banco/<nome>.jpg + .json). Erro claro se ainda não foi baixada."""
    jpg, meta = BANCO / f"{nome}.jpg", BANCO / f"{nome}.json"
    if not jpg.exists() or not meta.exists():
        raise SystemExit(f"Foto '{nome}' não está no banco. Peça em fotos/pedidos.json e espere o robô de fotos.")
    return jpg, json.loads(meta.read_text(encoding="utf-8"))


GRUPOS_FOTOS = RAIZ / "config" / "fotos_grupos.json"


def grupos_fotos():
    if not GRUPOS_FOTOS.exists():
        return {}
    return {k: v for k, v in json.loads(GRUPOS_FOTOS.read_text(encoding="utf-8")).items() if not k.startswith("_")}


def historico_fotos(conta):
    """Fotos usadas nos posts da página, do mais recente para o mais antigo (campo "fotos" do post.json;
    para posts antigos, deduz pelo crédito na legenda)."""
    creditos = {}
    for meta in BANCO.glob("*.json"):
        try:
            creditos[json.loads(meta.read_text(encoding="utf-8"))["credito"]] = meta.stem
        except (KeyError, ValueError):
            pass
    posts = []
    for arq in (RAIZ / "fila").glob(f"*-{conta}-*/post.json"):
        try:
            p = json.loads(arq.read_text(encoding="utf-8"))
        except ValueError:
            continue
        usadas = p.get("fotos") or [n for c, n in creditos.items() if c in p.get("legenda", "")]
        posts.append((p.get("quando", ""), usadas))
    posts.sort(reverse=True)
    return [f for _, usadas in posts for f in usadas]


def escolher_foto(conta, pedida, ja_nesta_pauta):
    """Rodízio de fotos (pedido do Luiz em 15/11/2026: "estamos usando a mesma arte de fundo demais").
    - "grupo:<nome>" escolhe a foto do grupo usada há mais tempo nesta página;
    - uma foto que pertence a um grupo e apareceu nos últimos 6 posts da página é trocada por outra do mesmo grupo;
    - foto fora de grupo é usada como pedida."""
    grupos = grupos_fotos()
    trocar = json.loads(GRUPOS_FOTOS.read_text(encoding="utf-8")).get("_trocar", {}) if GRUPOS_FOTOS.exists() else {}
    if pedida in trocar:  # foto que não deve mais ser usada (ex.: pessoa identificável)
        pedida = "grupo:" + trocar[pedida]
    if pedida.startswith("grupo:"):
        grupo = grupos.get(pedida[6:])
        if not grupo:
            raise SystemExit(f"Grupo de fotos desconhecido: {pedida} (veja config/fotos_grupos.json)")
    else:
        grupo = next((g for g in grupos.values() if pedida in g), None)
        if not grupo:
            return pedida
    hist = historico_fotos(conta)
    recentes = set(hist[:6]) | ja_nesta_pauta
    if not pedida.startswith("grupo:") and pedida not in recentes:
        return pedida
    disponiveis = [f for f in grupo if (BANCO / f"{f}.jpg").exists()]
    if not disponiveis:
        raise SystemExit(f"Nenhuma foto do grupo de '{pedida}' está no banco.")

    def ultima_vez(f):
        return hist.index(f) if f in hist else len(hist) + 1  # maior = usada há mais tempo (ou nunca)
    livres = [f for f in disponiveis if f not in ja_nesta_pauta] or disponiveis
    return max(livres, key=lambda f: (ultima_vez(f), -disponiveis.index(f)))


def moldura(miolo, card=None):
    fundo, credito = BG, ""
    if card and card.get("foto"):
        jpg, info = foto_info(card["foto"])
        # camada escura forte: o texto fica legível em qualquer foto
        fundo = (f"linear-gradient(180deg, rgba(15,17,21,0.80) 0%, rgba(15,17,21,0.55) 28%, rgba(15,17,21,0.70) 55%, "
                 f"rgba(15,17,21,0.94) 100%), url('{jpg.as_uri()}') center / cover no-repeat {BG}")
        credito = (f'<span style="position: absolute; right: 80px; bottom: 30px; font-size: 20px; color: {MUTED}">'
                   f'{e(info["credito"])} · Wikimedia Commons</span>')
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><style>{fontes_css()}
body{{margin:0}}</style></head><body>
<div id="card" style="position: relative; width: 1080px; height: 1350px; box-sizing: border-box; padding: 72px 80px; background: {fundo}; color: {FG}; font-family: 'Barlow', sans-serif; display: flex; flex-direction: column; gap: 36px">
{miolo}
{credito}
</div></body></html>'''


def selo_gratis(px=24):
    """Selo verde de transmissão grátis (TV aberta, YouTube, CazéTV...)."""
    return (f'<span style="display: inline-block; font-family: \'Barlow Condensed\', sans-serif; font-weight: 800; font-size: {px}px; '
            f'letter-spacing: 0.06em; background: #2FD17A; color: {BG}; border-radius: 6px; padding: 1px 10px; white-space: nowrap">GRÁTIS</span>')


def agenda(conta, card):
    cor = PAGINAS[conta]["cor"]
    itens = card["itens"]
    n = len(itens)
    titulo_px, det_px, pad, gap, h1_px, data_px = (50, 30, 22, 18, 124, 48) if n <= 4 else (44, 28, 18, 14, 112, 44) if n == 5 else (40, 26, 14, 12, 100, 40)
    linhas = []
    for it in itens:
        borda = f"box-shadow: inset 0 0 0 4px {cor}; " if it.get("destaque") else ""
        rotulo = (f'<span style="font-weight: 800; font-size: 22px; letter-spacing: 0.12em; color: {cor}">★ JOGO DO DIA</span>' if it.get("destaque") else "")
        gratis = (" " + selo_gratis(det_px - 4)) if it.get("gratis") else ""
        linhas.append(f'''<div style="display: flex; align-items: center; gap: 28px; background: {CARD}; {borda}border-radius: 18px; padding: {pad}px 24px"><div style="width: 150px; flex-shrink: 0; background: {cor}; color: {BG}; border-radius: 12px; padding: 10px 0; display: flex; flex-direction: column; align-items: center"><span style="font-family: 'Barlow Condensed', sans-serif; font-weight: 800; font-size: {data_px if len(it["data"]) <= 5 else data_px - 10}px; line-height: 1">{e(it["data"])}</span><span style="font-weight: 700; font-size: 26px">{e(it.get("sub"))}</span></div><div style="display: flex; flex-direction: column; gap: 4px; min-width: 0">{rotulo}<span style="font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: {titulo_px}px; line-height: 1">{e(it["titulo"])}</span><span style="font-size: {det_px}px; color: {MUTED}">{e(it.get("detalhe"))}{gratis}</span></div></div>''')
    miolo = f'''{topo(conta, cor, card["pilula"], False)}
<div style="display: flex; flex-direction: column; gap: 10px">
<span style="font-weight: 700; font-size: 32px; letter-spacing: 0.12em; color: {cor}">{e(card["chamada"])}</span>
<h1 style="margin: 0; font-family: 'Barlow Condensed', sans-serif; font-weight: 800; font-size: {h1_px}px; line-height: 0.9; text-transform: uppercase">{e(card["titulo"])}</h1>
</div>
<div style="display: flex; flex-direction: column; gap: {gap}px; flex-grow: 1; justify-content: center">
{"".join(linhas)}
</div>
{rodape(card["fonte"], card["cta"])}'''
    return moldura(miolo, card)



# Grade completa do dia (modelo "agenda esportiva" em tabela): uma linha por evento, cor por esporte.
CORES_ESPORTE = {"futebol": "#2FD17A", "tenis": "#C7E04A", "volei": "#FFB020", "basquete": "#FF7A45", "f1": "#FF4D5E",
                 "automobilismo": "#FF4D5E", "nfl": "#8C7BFF", "lutas": "#E04AC7", "atletismo": "#4CD3E0", "natacao": "#4C9AFF",
                 "surfe": "#3FB6A8", "rugby": "#D4A373", "outros": "#B4B8C0"}
ROTULO_ESPORTE = {"futebol": "FUTEBOL", "tenis": "TÊNIS", "volei": "VÔLEI", "basquete": "BASQUETE", "f1": "F1",
                  "automobilismo": "MOTOR", "nfl": "NFL", "lutas": "LUTAS", "atletismo": "ATLETISMO", "natacao": "NATAÇÃO",
                  "surfe": "SURFE", "rugby": "RÚGBI", "outros": "OUTROS"}
MAX_LINHAS_GRADE = 12


def grade(conta, card):
    """card: {"tipo": "grade", "pilula", "chamada", "titulo", "linhas": [{"hora","esporte","competicao","jogo","canal"}], "fonte", "cta"}"""
    cor = PAGINAS[conta]["cor"]
    linhas = card["linhas"]
    if len(linhas) > MAX_LINHAS_GRADE:
        raise SystemExit(f"Grade com {len(linhas)} linhas: o máximo é {MAX_LINHAS_GRADE} por card. Divida em mais cards no carrossel.")
    corpo = []
    for i, l in enumerate(linhas):
        esp = l.get("esporte", "outros")
        ce = CORES_ESPORTE.get(esp, CORES_ESPORTE["outros"])
        fundo = CARD if i % 2 == 0 else BG
        corpo.append(f'''<div style="display: grid; grid-template-columns: 112px 8px 1fr 230px; align-items: center; gap: 18px; background: {fundo}; border-radius: 10px; padding: 7px 18px">
<span style="font-family: 'Barlow Condensed', sans-serif; font-weight: 800; font-size: 40px; font-variant-numeric: tabular-nums">{e(l["hora"])}</span>
<span style="align-self: stretch; border-radius: 4px; background: {ce}"></span>
<div style="display: flex; flex-direction: column; min-width: 0"><span style="font-weight: 700; font-size: 30px; line-height: 1.08; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">{e(l["jogo"])}</span><span style="font-size: 21px; line-height: 1.2; color: {MUTED}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis"><b style="color: {ce}; letter-spacing: 0.06em">{e(ROTULO_ESPORTE.get(esp, esp.upper()))}</b> · {e(l.get("competicao"))}</span></div>
<span style="display: flex; flex-direction: column; align-items: flex-end; gap: 4px; font-size: 25px; font-weight: 600; text-align: right; line-height: 1.1">{e(l.get("canal"))}{selo_gratis(22) if l.get("gratis") else ""}</span>
</div>''')
    miolo = f'''{topo(conta, cor, card["pilula"], True)}
<div style="display: flex; flex-direction: column; gap: 6px">
<span style="font-weight: 700; font-size: 28px; letter-spacing: 0.12em; color: {cor}">{e(card["chamada"])}</span>
<h1 style="margin: 0; font-family: 'Barlow Condensed', sans-serif; font-weight: 800; font-size: 72px; line-height: 0.9; text-transform: uppercase">{e(card["titulo"])}</h1>
</div>
<div style="display: flex; flex-direction: column; gap: 5px; flex-grow: 1; margin-top: -12px">
{"".join(corpo)}
</div>
{rodape(card["fonte"], card["cta"])}'''
    return moldura(miolo, card)


TIMES_ARQ = RAIZ / "config" / "times.json"


def selo(nome, cor, px=84):
    """Selo do time: sigla nas cores do clube, num círculo. Nunca o escudo (marca registrada do clube)."""
    times = json.loads(TIMES_ARQ.read_text(encoding="utf-8")) if TIMES_ARQ.exists() else {}
    times.pop("_leia", None)
    t = times.get(nome, {})
    sigla = t.get("sigla") or "".join(ch for ch in nome.upper() if ch.isalpha())[:3]
    c1, c2 = t["cores"][:2] if len(t.get("cores", [])) >= 2 else ("#3A3F48", cor)
    return (f'<span style="flex-shrink: 0; width: {px}px; height: {px}px; border-radius: 50%; background: {c1}; border: {max(4, px // 14)}px solid {c2}; '
            f'box-shadow: 0 0 0 4px {LINE}; display: flex; align-items: center; justify-content: center; '
            f'font-family: \'Barlow Condensed\', sans-serif; font-weight: 800; font-size: {px * 36 // 100}px; color: {t.get("texto", "#FFFFFF")}; letter-spacing: .02em">{e(sigla)}</span>')


def placar(conta, card):
    """Placar por competição: [{"competicao": "...", "jogos": [{"casa","gc","fora","gf","nota","pc","pf","avanca"}]}] + "destaque" opcional.
    Mata-mata: "pc"/"pf" = pênaltis (casa/fora) e "avanca": "casa"|"fora" = quem se classificou; aparece "Pênaltis: 4 × 5 · Palmeiras avança"."""
    cor = PAGINAS[conta]["cor"]
    grupos = card["grupos"]
    n = sum(len(g["jogos"]) for g in grupos)
    nome_px, sel_px, gol_px, h1_px = (46, 84, 58, 104) if n <= 4 else (40, 72, 50, 88) if n <= 6 else (34, 62, 44, 76)
    blocos = []
    for g in grupos:
        linhas = []
        for j in g["jogos"]:
            gc, gf = str(j.get("gc", "")), str(j.get("gf", ""))
            vc = gc.isdigit() and gf.isdigit() and int(gc) > int(gf)
            vf = gc.isdigit() and gf.isdigit() and int(gf) > int(gc)
            # Mata-mata: "pc"/"pf" = pênaltis; "avanca": "casa"/"fora" = quem se classificou (agregado ou pênaltis).
            # Quem avança fica em branco, mesmo que tenha perdido o jogo (ex.: Vasco 2 x 1 Palmeiras, Palmeiras 5 x 4 nos pênaltis).
            pc, pf = str(j.get("pc", "")), str(j.get("pf", ""))
            av = j.get("avanca")
            if not av and pc.isdigit() and pf.isdigit() and pc != pf:
                av = "casa" if int(pc) > int(pf) else "fora"
            if av in ("casa", "fora"):
                vc, vf = av == "casa", av == "fora"
            extra = []
            if pc.isdigit() and pf.isdigit():
                extra.append(f"Pênaltis: {pc} × {pf}")
            if av in ("casa", "fora"):
                extra.append(f"{j[av]} avança" if not j.get("avanca_txt") else j["avanca_txt"])
            nc = f'<span style="font-family: \'Barlow Condensed\', sans-serif; font-weight: 700; font-size: {nome_px}px; color: {FG if vc or not vf else MUTED}; text-align: right; flex: 1; min-width: 0">{e(j["casa"])}</span>'
            nf = f'<span style="font-family: \'Barlow Condensed\', sans-serif; font-weight: 700; font-size: {nome_px}px; color: {FG if vf or not vc else MUTED}; flex: 1; min-width: 0">{e(j["fora"])}</span>'
            meio = (f'<span style="flex-shrink: 0; font-family: \'Barlow Condensed\', sans-serif; font-weight: 800; font-size: {gol_px}px; background: {BG}; border-radius: 12px; padding: 0 18px; white-space: nowrap">'
                    f'{e(gc)}<span style="color: {cor}; padding: 0 10px">×</span>{e(gf)}</span>')
            nota = ""
            if extra:
                nota += f'<div style="font-size: 26px; font-weight: 700; color: {cor}; text-align: center; margin-top: -2px">{e(" · ".join(extra))}</div>'
            if j.get("nota"):
                nota += f'<div style="font-size: 24px; color: {MUTED}; text-align: center; margin-top: -4px">{e(j["nota"])}</div>'
            linhas.append(f'<div style="background: {CARD}; border-radius: 18px; padding: 10px 18px"><div style="display: flex; align-items: center; gap: 18px">{selo(j["casa"], cor, sel_px)}{nc}{meio}{nf}{selo(j["fora"], cor, sel_px)}</div>{nota}</div>')
        blocos.append(f'<div style="display: flex; flex-direction: column; gap: 12px"><span style="align-self: center; font-family: \'Barlow Condensed\', sans-serif; font-weight: 700; font-size: 34px; letter-spacing: .06em; text-transform: uppercase; border: 2px solid {cor}; color: {cor}; border-radius: 999px; padding: 4px 26px">{e(g["competicao"])}</span>{"".join(linhas)}</div>')
    dest = ""
    if card.get("destaque"):
        dest = (f'<div style="background: {cor}; color: {BG}; border-radius: 18px; padding: 18px 26px; font-size: 32px; line-height: 1.3; text-align: center">'
                f'<b>★ {e(card.get("destaque_rotulo", "DESTAQUE DA NOITE"))}:</b> {e(card["destaque"])}</div>')
    miolo = f'''{topo(conta, cor, card["pilula"], False)}
<div style="display: flex; flex-direction: column; gap: 10px">
<span style="font-weight: 700; font-size: 32px; letter-spacing: 0.12em; color: {cor}">{e(card["chamada"])}</span>
<h1 style="margin: 0; font-family: 'Barlow Condensed', sans-serif; font-weight: 800; font-size: {h1_px}px; line-height: 0.9; text-transform: uppercase">{e(card["titulo"])}</h1>
</div>
<div style="display: flex; flex-direction: column; gap: 22px; flex-grow: 1; justify-content: center">
{"".join(blocos)}
{dest}
</div>
{rodape(card["fonte"], card["cta"])}'''
    return moldura(miolo, card)

def destaque(conta, card):
    cor = PAGINAS[conta]["cor"]
    partes = [f'<span style="font-weight: 700; font-size: 32px; letter-spacing: 0.12em; color: {cor}">{e(card["chamada"])}</span>']
    if card.get("grande"):
        partes.append(f'<span style="font-family: \'Barlow Condensed\', sans-serif; font-weight: 800; font-size: 230px; line-height: 0.85; color: {cor}">{e(card["grande"])}</span>')
    tam = card.get("titulo_px") or (136 if len(card["titulo"]) <= 30 else 112)
    partes.append(f'<h1 style="margin: 0; font-family: \'Barlow Condensed\', sans-serif; font-weight: 800; font-size: {tam}px; line-height: 0.92; text-transform: uppercase">{e(card["titulo"])}</h1>')
    if card.get("caixas"):
        caixas = "".join(f'<div style="background: {CARD}; border-radius: 18px; padding: 22px 26px; display: flex; flex-direction: column; gap: 6px"><span style="font-size: 28px; color: {MUTED}">{e(a)}</span><span style="font-family: \'Barlow Condensed\', sans-serif; font-weight: 700; font-size: 44px">{e(b)}</span></div>' for a, b in card["caixas"])
        partes.append(f'<div style="display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px">{caixas}</div>')
    if card.get("linhas"):
        for d, a, b in card["linhas"]:
            partes.append(f'<div style="display: flex; align-items: center; gap: 28px; background: {CARD}; border-radius: 18px; padding: 22px 26px"><span style="font-family: \'Barlow Condensed\', sans-serif; font-weight: 800; font-size: 72px; color: {cor}; width: 190px; flex-shrink: 0">{e(d)}</span><div style="display: flex; flex-direction: column; gap: 4px"><span style="font-family: \'Barlow Condensed\', sans-serif; font-weight: 700; font-size: 50px; line-height: 1">{e(a)}</span><span style="font-size: 30px; color: {MUTED}">{e(b)}</span></div></div>')
    if card.get("nota"):
        partes.append(f'<span style="font-size: 30px; color: {MUTED}">{e(card["nota"])}</span>')
    miolo = f'''{topo(conta, cor, card["pilula"], True)}
<div style="flex-grow: 1; display: flex; flex-direction: column; justify-content: center; gap: 28px">
{chr(10).join(partes)}
</div>
{rodape(card["fonte"], card["cta"])}'''
    return moldura(miolo, card)


def frente(conta, card):
    """Série "Frente a Frente" (pedido do Luiz em 19/11/2026): dois lados, um número grande em cada e a comparação linha a linha.
    Sem foto de pessoa e sem escudo: cada lado é uma cor, o nome em letra grande e os adversários em texto.
    card: {"tipo": "frente", "pilula", "chamada", "titulo",
           "lados": [{"nome", "periodo", "cor", "grande", "grande_rotulo", "chips": ["Argentina", ...], "chips_rotulo"}, {...}],
           "linhas": [["Jogos", "81", "22", "a"|"b"|""], ...],   # 4º campo opcional: qual lado leva vantagem
           "nota", "fonte", "cta"}"""
    cor = PAGINAS[conta]["cor"]
    a, b = card["lados"]
    n_chips = max(len(a.get("chips", [])), len(b.get("chips", [])))
    chip_px = 24 if n_chips <= 6 else 21

    def coluna(l):
        c = l.get("cor", cor)
        chips = "".join(f'<span style="font-size: {chip_px}px; font-weight: 600; background: {BG}; border: 2px solid {c}; border-radius: 999px; padding: 2px 12px; white-space: nowrap">{e(x)}</span>' for x in l.get("chips", []))
        bloco_chips = (f'<div style="display: flex; flex-direction: column; gap: 8px"><span style="font-size: 20px; font-weight: 700; letter-spacing: .1em; color: {MUTED}">{e(l.get("chips_rotulo", "DERROTAS PARA"))}</span>'
                       f'<div style="display: flex; flex-wrap: wrap; gap: 8px">{chips}</div></div>') if chips else ""
        return f'''<div style="flex: 1; min-width: 0; background: {CARD}; border-top: 10px solid {c}; border-radius: 18px; padding: 26px 26px 24px; display: flex; flex-direction: column; gap: 14px">
<div style="display: flex; flex-direction: column; gap: 2px"><span style="font-family: 'Barlow Condensed', sans-serif; font-weight: 800; font-size: 74px; line-height: .9; text-transform: uppercase">{e(l["nome"])}</span><span style="font-size: 26px; color: {MUTED}">{e(l.get("periodo"))}</span></div>
<div style="display: flex; align-items: baseline; gap: 14px"><span style="font-family: 'Barlow Condensed', sans-serif; font-weight: 800; font-size: 170px; line-height: .82; color: {c}">{e(l["grande"])}</span><span style="font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 38px; line-height: 1; text-transform: uppercase">{e(l.get("grande_rotulo"))}</span></div>
{bloco_chips}
</div>'''

    linhas = []
    for i, ln in enumerate(card.get("linhas", [])):
        rot, va, vb = ln[:3]
        lado = ln[3] if len(ln) > 3 else ""
        ca = a.get("cor", cor) if lado == "a" else FG
        cb = b.get("cor", cor) if lado == "b" else FG
        fundo = CARD if i % 2 == 0 else BG
        linhas.append(f'''<div style="display: grid; grid-template-columns: 1fr 300px 1fr; align-items: center; background: {fundo}; border-radius: 10px; padding: 6px 22px">
<span style="font-family: 'Barlow Condensed', sans-serif; font-weight: 800; font-size: 44px; color: {ca}">{e(va)}</span>
<span style="font-size: 24px; font-weight: 700; letter-spacing: .08em; color: {MUTED}; text-align: center; text-transform: uppercase">{e(rot)}</span>
<span style="font-family: 'Barlow Condensed', sans-serif; font-weight: 800; font-size: 44px; color: {cb}; text-align: right">{e(vb)}</span>
</div>''')
    nota = f'<span style="font-size: 26px; color: {MUTED}; line-height: 1.3">{e(card["nota"])}</span>' if card.get("nota") else ""
    miolo = f'''{topo(conta, cor, card["pilula"], True)}
<div style="display: flex; flex-direction: column; gap: 6px">
<span style="font-weight: 700; font-size: 30px; letter-spacing: 0.12em; color: {cor}">{e(card["chamada"])}</span>
<h1 style="margin: 0; font-family: 'Barlow Condensed', sans-serif; font-weight: 800; font-size: 96px; line-height: 0.9; text-transform: uppercase">{e(card["titulo"])}</h1>
</div>
<div style="display: flex; gap: 20px">{coluna(a)}{coluna(b)}</div>
<div style="display: flex; flex-direction: column; gap: 4px; flex-grow: 1; justify-content: center">{"".join(linhas)}</div>
{nota}
{rodape(card["fonte"], card["cta"])}'''
    return moldura(miolo, card)


def campeao(conta, card):
    """Post especial de CAMPEÃO (pedido do Luiz em 29/11/2026): sempre que um time ou atleta for campeão.
    Sem escudo, logo ou foto: o campeão aparece pelo selo (sigla nas cores de config/times.json) e por faixas nas cores dele.
    card: {"tipo": "campeao", "pilula": "CAMPEÃO", "chamada": "LIBERTADORES 2026", "time": "Flamengo",
           "sigla"?: "FLA", "cores"?: ["#C8102E", "#000000"],   # para atleta/seleção fora de config/times.json
           "titulo": "Flamengo é campeão", "numero"?: "4º", "numero_rotulo"?: "título da Libertadores",
           "decisao"?: "Final: Flamengo 2 × 1 Palmeiras", "caixas"?: [["Campanha", "9V 3E 1D"], ...] (até 4),
           "nota"?, "fonte", "cta"}"""
    cor = PAGINAS[conta]["cor"]
    times = json.loads(TIMES_ARQ.read_text(encoding="utf-8")) if TIMES_ARQ.exists() else {}
    t = times.get(card.get("time", ""), {}) if isinstance(times, dict) else {}
    cores = card.get("cores") or t.get("cores") or [cor, FG]
    c1, c2 = (cores + [FG])[:2]
    if card.get("cores") or card.get("sigla"):
        sig = card.get("sigla") or "".join(ch for ch in card.get("time", "").upper() if ch.isalpha())[:3]
        selo_html = (f'<span style="flex-shrink: 0; width: 230px; height: 230px; border-radius: 50%; background: {c1}; border: 16px solid {c2}; box-shadow: 0 0 0 6px {LINE}; '
                     f'display: flex; align-items: center; justify-content: center; font-family: \'Barlow Condensed\', sans-serif; font-weight: 800; font-size: 84px; color: {card.get("texto", "#FFFFFF")}">{e(sig)}</span>')
    else:
        selo_html = selo(card.get("time", ""), cor, 230)
    faixas = (f'<div style="display: flex; height: 14px; border-radius: 7px; overflow: hidden"><span style="flex: 2; background: {c1}"></span>'
              f'<span style="flex: 2; background: {cor}"></span></div>')
    num = ""
    if card.get("numero"):
        num = (f'<div style="display: flex; align-items: baseline; gap: 18px"><span style="font-family: \'Barlow Condensed\', sans-serif; font-weight: 800; font-size: 150px; line-height: .85; color: {cor}">{e(card["numero"])}</span>'
               f'<span style="font-family: \'Barlow Condensed\', sans-serif; font-weight: 700; font-size: 46px; line-height: 1; text-transform: uppercase">{e(card.get("numero_rotulo", ""))}</span></div>')
    tam = card.get("titulo_px") or (118 if len(card["titulo"]) <= 22 else 96 if len(card["titulo"]) <= 32 else 80)
    dec = (f'<div style="background: {cor}; color: {BG}; border-radius: 18px; padding: 16px 26px; font-family: \'Barlow Condensed\', sans-serif; font-weight: 800; font-size: 46px; text-align: center">'
           f'{e(card["decisao"])}</div>') if card.get("decisao") else ""
    caixas = ""
    if card.get("caixas"):
        cx = "".join(f'<div style="background: {CARD}; border-radius: 18px; padding: 18px 24px; display: flex; flex-direction: column; gap: 4px"><span style="font-size: 26px; color: {MUTED}">{e(a)}</span><span style="font-family: \'Barlow Condensed\', sans-serif; font-weight: 700; font-size: 42px; line-height: 1.05">{e(b)}</span></div>' for a, b in card["caixas"][:4])
        caixas = f'<div style="display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px">{cx}</div>'
    nota = f'<span style="font-size: 26px; color: {MUTED}; line-height: 1.3">{e(card["nota"])}</span>' if card.get("nota") else ""
    miolo = f'''{topo(conta, cor, card["pilula"], True)}
<div style="flex-grow: 1; display: flex; flex-direction: column; justify-content: center; gap: 24px">
<span style="font-weight: 700; font-size: 34px; letter-spacing: 0.14em; color: {cor}">🏆 {e(card["chamada"])}</span>
<div style="display: flex; align-items: center; gap: 34px">{selo_html}
<div style="display: flex; flex-direction: column; gap: 14px; min-width: 0"><h1 style="margin: 0; font-family: 'Barlow Condensed', sans-serif; font-weight: 800; font-size: {tam}px; line-height: 0.9; text-transform: uppercase">{e(card["titulo"])}</h1>{num}</div></div>
{faixas}
{dec}
{caixas}
{nota}
</div>
{rodape(card["fonte"], card["cta"])}'''
    return moldura(miolo, card)


def duelo(conta, card):
    """Formato "Duelo" (pedido do Luiz em 23/11/2026): A vs B, um de cada lado, e o público escolhe nos comentários.
    Sem foto, marca, logo ou pôster: só os nomes em texto e uma cor por lado.
    card: {"tipo": "duelo", "pilula": "DUELO", "chamada", "pergunta", "a": {"nome", "detalhe", "cor"?}, "b": {...},
           "resultado"?: {"a": 64, "b": 36} (no post do resultado), "fonte", "cta"}"""
    cor = PAGINAS[conta]["cor"]
    a, b = card["a"], card["b"]
    ca, cb = a.get("cor", cor), b.get("cor", "#F3EFE6")
    res = card.get("resultado")

    def lado(l, c, letra, pct):
        maior = max(len(w) for w in l["nome"].split()) if l["nome"].split() else 1
        tam = int(min(96, 360 / (0.5 * maior), 96 if len(l["nome"]) <= 14 else 74 if len(l["nome"]) <= 24 else 58))
        barra = (f'<div style="font-family: \'Barlow Condensed\', sans-serif; font-weight: 800; font-size: 120px; line-height: .9; color: {c}">{pct}%</div>'
                 if pct is not None else "")
        return f'''<div style="flex: 1; min-width: 0; background: {CARD}; border-radius: 22px; border-top: 12px solid {c}; padding: 34px 40px; display: flex; flex-direction: column; justify-content: center; gap: 18px; text-align: center">
<span style="align-self: center; width: 84px; height: 84px; border-radius: 50%; background: {c}; color: {BG}; display: flex; align-items: center; justify-content: center; font-family: 'Barlow Condensed', sans-serif; font-weight: 800; font-size: 56px">{letra}</span>
<span style="font-family: 'Barlow Condensed', sans-serif; font-weight: 800; font-size: {tam}px; line-height: .92; text-transform: uppercase">{e(l["nome"])}</span>
{f'<span style="font-size: 28px; color: {MUTED}; line-height: 1.3">{e(l["detalhe"])}</span>' if l.get("detalhe") else ""}
{barra}
</div>'''

    pa = pb = None
    if res:
        pa, pb = res.get("a"), res.get("b")
    miolo = f'''{topo(conta, cor, card.get("pilula", "DUELO"), True)}
<div style="display: flex; flex-direction: column; gap: 8px">
<span style="font-weight: 700; font-size: 30px; letter-spacing: 0.12em; color: {cor}">{e(card.get("chamada", ""))}</span>
<h1 style="margin: 0; font-family: 'Barlow Condensed', sans-serif; font-weight: 800; font-size: 92px; line-height: 0.92; text-transform: uppercase">{e(card["pergunta"])}</h1>
</div>
<div style="flex-grow: 1; display: flex; align-items: stretch; gap: 0; position: relative">
{lado(a, ca, "A", pa)}
<div style="width: 48px; position: relative"><span style="position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%); width: 108px; height: 108px; border-radius: 50%; background: {BG}; border: 6px solid {cor}; display: flex; align-items: center; justify-content: center; font-family: 'Barlow Condensed', sans-serif; font-weight: 800; font-size: 52px; z-index: 2">VS</span></div>
{lado(b, cb, "B", pb)}
</div>
{rodape(card["fonte"], card.get("cta", "Comente A ou B"))}'''
    return moldura(miolo, card)


def pergunta(conta, card):
    """Card de engajamento: uma pergunta grande e até 4 opções para responder nos comentários."""
    cor = PAGINAS[conta]["cor"]
    tam = card.get("titulo_px") or (112 if len(card["titulo"]) <= 40 else 92)
    partes = [f'<span style="font-weight: 700; font-size: 32px; letter-spacing: 0.12em; color: {cor}">{e(card["chamada"])}</span>',
              f'<h1 style="margin: 0; font-family: \'Barlow Condensed\', sans-serif; font-weight: 800; font-size: {tam}px; line-height: 0.95; text-transform: uppercase">{e(card["titulo"])}</h1>']
    if card.get("contexto"):
        partes.append(f'<span style="font-size: 32px; color: {MUTED}; line-height: 1.3">{e(card["contexto"])}</span>')
    opcoes = card.get("opcoes") or []
    if opcoes:
        letras = "ABCD"
        caixas = "".join(f'<div style="display: flex; align-items: center; gap: 22px; background: {CARD}; border-radius: 18px; padding: 22px 26px"><span style="flex-shrink: 0; width: 64px; height: 64px; border-radius: 14px; background: {cor}; color: {BG}; display: flex; align-items: center; justify-content: center; font-family: \'Barlow Condensed\', sans-serif; font-weight: 800; font-size: 44px">{letras[i]}</span><span style="font-family: \'Barlow Condensed\', sans-serif; font-weight: 700; font-size: 46px; line-height: 1.05">{e(o)}</span></div>' for i, o in enumerate(opcoes[:4]))
        partes.append(f'<div style="display: flex; flex-direction: column; gap: 14px">{caixas}</div>')
    miolo = f'''{topo(conta, cor, card["pilula"], True)}
<div style="flex-grow: 1; display: flex; flex-direction: column; justify-content: center; gap: 30px">
{chr(10).join(partes)}
</div>
{rodape(card.get("fonte", ""), card.get("cta", "Responda nos comentários"))}'''
    return moldura(miolo, card)


def texto(conta, card):
    """Slide de comentário: título, um parágrafo curto e até 4 tópicos, ou um número grande."""
    cor = PAGINAS[conta]["cor"]
    tam = card.get("titulo_px") or (96 if len(card["titulo"]) <= 34 else 80)
    partes = [f'<span style="font-weight: 700; font-size: 32px; letter-spacing: 0.12em; color: {cor}">{e(card["chamada"])}</span>',
              f'<h2 style="margin: 0; font-family: \'Barlow Condensed\', sans-serif; font-weight: 800; font-size: {tam}px; line-height: 0.95; text-transform: uppercase">{e(card["titulo"])}</h2>']
    if card.get("grande"):
        partes.append(f'<span style="font-family: \'Barlow Condensed\', sans-serif; font-weight: 800; font-size: 170px; line-height: 0.9; color: {cor}">{e(card["grande"])}</span>')
    if card.get("texto"):
        partes.append(f'<p style="margin: 0; font-size: 38px; line-height: 1.35; color: {FG}">{e(card["texto"])}</p>')
    if card.get("topicos"):
        itens = "".join(f'<div style="display: flex; gap: 18px; align-items: flex-start"><span style="flex-shrink: 0; width: 14px; height: 14px; margin-top: 16px; border-radius: 4px; background: {cor}"></span><span style="font-size: 36px; line-height: 1.3">{e(t)}</span></div>' for t in card["topicos"][:4])
        partes.append(f'<div style="display: flex; flex-direction: column; gap: 16px; background: {CARD}; border-radius: 18px; padding: 28px 30px">{itens}</div>')
    miolo = f'''{topo(conta, cor, card["pilula"], False)}
<div style="flex-grow: 1; display: flex; flex-direction: column; justify-content: center; gap: 30px">
{chr(10).join(partes)}
</div>
{rodape(card.get("fonte", ""), card.get("cta", "Arraste →"))}'''
    return moldura(miolo, card)


def seguir(conta, card=None):
    """Último slide dos carrosséis: lembrete para seguir, ativar avisos, salvar e mandar para alguém."""
    card = card or {}
    cor = PAGINAS[conta]["cor"]
    passos = [("1", "Siga @" + conta, "O Instagram não mostra todo post para todo mundo. Seguindo, você vê os próximos."),
              ("2", "Ative as notificações", "Toque no sininho do perfil e escolha Posts."),
              ("3", "Salve e mande para alguém", "Salvar e compartilhar faz o post chegar a mais gente.")]
    caixas = "".join(f'<div style="display: flex; align-items: center; gap: 26px; background: {CARD}; border-radius: 18px; padding: 24px 28px"><span style="flex-shrink: 0; width: 72px; height: 72px; border-radius: 16px; background: {cor}; color: {BG}; display: flex; align-items: center; justify-content: center; font-family: \'Barlow Condensed\', sans-serif; font-weight: 800; font-size: 50px">{n}</span><div style="display: flex; flex-direction: column; gap: 4px"><span style="font-family: \'Barlow Condensed\', sans-serif; font-weight: 700; font-size: 50px; line-height: 1">{e(t)}</span><span style="font-size: 28px; color: {MUTED}; line-height: 1.3">{e(d)}</span></div></div>' for n, t, d in passos)
    miolo = f'''{topo(conta, cor, card.get("pilula", "NÃO PERCA O PRÓXIMO"), True)}
<div style="flex-grow: 1; display: flex; flex-direction: column; justify-content: center; gap: 30px">
<span style="font-weight: 700; font-size: 32px; letter-spacing: 0.12em; color: {cor}">GOSTOU?</span>
<h1 style="margin: 0; font-family: 'Barlow Condensed', sans-serif; font-weight: 800; font-size: 120px; line-height: 0.92; text-transform: uppercase">Esse post pode não aparecer de novo</h1>
<span style="font-size: 36px; line-height: 1.3">{e(card.get("promessa") or PAGINAS[conta]["promessa"])}</span>
<div style="display: flex; flex-direction: column; gap: 14px">{caixas}</div>
</div>
{rodape("", "@" + conta)}'''
    return moldura(miolo, card)



LINHA_WHATSAPP = "📲 Quer a agenda no WhatsApp? Comente AGENDA que a gente te manda o link."


def linha_whatsapp(conta, card):
    """Agenda completa do @esportesnatela: põe a linha do canal de WhatsApp antes das hashtags (pedido do Luiz, 04/11/2026).
    Quem comenta AGENDA recebe o link pelo robô de comentários (config/respostas.json)."""
    legenda = card["legenda"]
    if conta != "esportesnatela" or card.get("sufixo") != "agenda-completa" or "WhatsApp" in legenda:
        return legenda
    linhas = legenda.rstrip().split("\n")
    i = len(linhas)
    while i > 0 and linhas[i - 1].strip().startswith("#"):
        i -= 1
    return "\n".join(linhas[:i]).rstrip() + "\n" + LINHA_WHATSAPP + ("\n\n" + "\n".join(linhas[i:]) if i < len(linhas) else "")

def renderizar(trabalhos):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        nav = p.chromium.launch()
        pag = nav.new_page(viewport={"width": 1080, "height": 1350})
        for htm, destino in trabalhos:
            destino.parent.mkdir(parents=True, exist_ok=True)
            tmp = destino.with_suffix(".html")
            tmp.write_text(htm, encoding="utf-8")
            pag.goto(tmp.as_uri())
            pag.evaluate("document.fonts.ready")
            sobra = pag.evaluate("(() => { const c = document.getElementById('card'); return c.scrollHeight > c.clientHeight + 1; })()")
            if sobra:
                raise SystemExit(f"O texto não coube no card: {destino}")
            pag.locator("#card").screenshot(path=str(destino), type="jpeg", quality=92)
            tmp.unlink()
        nav.close()


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    pauta_arq = Path(sys.argv[1])
    previa = "--previa" in sys.argv
    pauta = json.loads(pauta_arq.read_text(encoding="utf-8"))
    trabalhos, posts = [], []
    for conta, cards in pauta["contas"].items():
        if conta not in PAGINAS:
            raise SystemExit(f"Conta desconhecida: {conta}")
        usadas_conta = set()
        for card in cards:
            subcards = list(card["cards"]) if card["tipo"] == "carrossel" else [card]
            # todo carrossel termina com o lembrete de seguir (desligue com "sem_seguir": true)
            if card["tipo"] == "carrossel" and not card.get("sem_seguir") and subcards[-1]["tipo"] != "seguir":
                subcards.append({"tipo": "seguir", "chamada": "SIGA", "titulo": "Esse post pode não aparecer de novo",
                                 "alt": f"Siga @{conta} e ative as notificações para não perder os próximos posts"})
            nome = f'{card["quando"][:10]}-{conta}-{card["tipo"]}'
            if card.get("sufixo"):
                nome += "-" + card["sufixo"]
            pasta = (RAIZ / "previa" / pauta_arq.stem) if previa else (RAIZ / "fila" / nome)
            midias, alts, creditos, fotos_post = [], [], [], []
            for sub in subcards:
                if sub.get("foto"):
                    sub["foto"] = escolher_foto(conta, sub["foto"], usadas_conta)
                    usadas_conta.add(sub["foto"])
                    fotos_post.append(sub["foto"])
            for i, sub in enumerate(subcards, 1):
                PROMESSA["txt"] = (promessa_de(conta).get("curta", "") if i == 1 and sub["tipo"] != "seguir" and not card.get("sem_promessa") else "")
                htm = {"agenda": agenda, "placar": placar, "destaque": destaque, "pergunta": pergunta, "texto": texto, "seguir": seguir, "grade": grade, "frente": frente, "duelo": duelo, "campeao": campeao}[sub["tipo"]](conta, sub)
                arq = f"{i:02d}.jpg"
                img = pasta / (f"{nome}-{arq}" if previa else arq)
                trabalhos.append((htm, img))
                midias.append(arq)
                alts.append(sub.get("alt") or f'{sub["chamada"]}: {sub["titulo"]}')
                if sub.get("foto"):
                    c = foto_info(sub["foto"])[1]["credito"] + ", Wikimedia Commons"
                    if c not in creditos:
                        creditos.append(c)
            if card.get("alt") and len(subcards) == 1:
                alts = [card["alt"]]
            if not previa:
                posts.append((pasta, conta, card, midias, alts, creditos, fotos_post))
            elif fotos_post:
                print(f"fotos de {nome}: {', '.join(fotos_post)}")
    PROMESSA["txt"] = ""
    renderizar(trabalhos)
    for pasta, conta, card, midias, alts, creditos, fotos_post in posts:
        legenda = linha_whatsapp(conta, card)
        linha_p = promessa_de(conta).get("linha", "")
        if linha_p and not card.get("sem_promessa") and linha_p not in legenda:
            partes = legenda.split("\n", 1)
            legenda = partes[0] + "\n" + linha_p + ("\n" + partes[1] if len(partes) > 1 else "")
        if creditos:
            legenda += "\n\n📷 " + " | ".join(creditos)
        post = {
            "conta": conta,
            "tipo": "carrossel" if len(midias) > 1 else "imagem",
            "redes": card.get("redes", ["instagram", "facebook"] + (["tiktok"] if conta in TIKTOK_AUTO else [])),
            "quando": card["quando"],
            "status": "aprovado",
            "midias": midias,
            "textos_alternativos": alts,
            "legenda": legenda,
        }
        # links da bio: [{"titulo": "...", "url": "https://..."}] — aparecem na página de links do perfil
        if card.get("links"):
            post["links"] = card["links"]
        if fotos_post:
            post["fotos"] = fotos_post  # para o rodízio de fotos não repetir o fundo
        (pasta / "post.json").write_text(json.dumps(post, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for _, img in trabalhos:
        print(img.relative_to(RAIZ))


if __name__ == "__main__":
    main()
