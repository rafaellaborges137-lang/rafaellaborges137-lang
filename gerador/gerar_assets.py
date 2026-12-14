"""Gera os SVGs do README de perfil, em português e em inglês.

Uso, na raiz do repositório:
    pip install fonttools uharfbuzz
    python gerador/gerar_assets.py

Todo texto vira contorno (path), porque um SVG aberto com <img> não carrega
fontes. As fontes (Bungee, Pinyon Script e Poppins, licença OFL) são baixadas
do repositório google/fonts na primeira execução e ficam em gerador/fontes/,
fora do Git.
"""
import bisect
import html
import math
import random
import urllib.request
from pathlib import Path

import uharfbuzz as hb
from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

RAIZ = Path(__file__).resolve().parent.parent
PASTA_FONTES = RAIZ / "gerador" / "fontes"
SAIDA = RAIZ / "assets"

FONTES = {
    "Bungee-Regular.ttf": "bungee",
    "PinyonScript-Regular.ttf": "pinyonscript",
    "Poppins-Medium.ttf": "poppins",
    "Poppins-SemiBold.ttf": "poppins",
    "Poppins-Bold.ttf": "poppins",
    "Poppins-ExtraBold.ttf": "poppins",
    "Poppins-ExtraBoldItalic.ttf": "poppins",
}

# cores do portfólio
NIGHT, NAVY, PLUM, INK = "#0D0A1C", "#26215C", "#55205E", "#1B1740"
LIME, HOT, PINK, SKY = "#D4EC80", "#FF5FAE", "#F5B8DC", "#A9C2E8"
VIO, CREAM, WHITE, LILAS = "#5B4BD6", "#FFF4EA", "#FFFFFF", "#9C8CFF"
TEXTO_CARTAO = "#544C7A"
E4 = "M0-48 12-12 48 0 12 12 0 48-12 12-48 0-12-12Z"  # estrela de 4 pontas
E8 = "M0-48 9-14 42-24 18 2 40 30 6 20 0 48-6 20-40 30-18 2-42-24-9-14Z"

# ---------------------------------------------------------------- textos
TEXTOS = {
    "pt": {
        "canto": "Engenharia de Software",
        "subtitulo": "Engenharia de Software · IA aplicada",
        "selo": "IA · DADOS · WEB · IA · DADOS · WEB · ",
        "falas": ["oi!", "splash!", "uhuul!"],
        "pilulas": [("dados", "Ciência de dados"), ("visao", "Visão computacional"), ("web", "Desenvolvimento web")],
        "sobre": "Sobre mim",
        "tecnologias": "Tecnologias",
        "formacao": "Formação",
        "experiencia": "Experiência",
        "projetos": "Sumário de projetos",
        "ver": "Ver no GitHub",
        "conversar": "Vamos conversar?",
        "conversar_sub": "Me chame pelo LinkedIn ou por e-mail.",
        "fala_contato": "Bora conversar?",
        "email": "E-mail",
        "portfolio": "Portfólio",
        "fala_trajetoria": "Da manutenção de aviões à IA: tá tudo aqui.",
        "fala_projetos": "Começa pelo detector de fake news: fiz o modelo, a API e a extensão.",
        "titulo_trajetoria": "Formação e experiência",
    },
    "en": {
        "canto": "Software Engineering",
        "subtitulo": "Software Engineering · Applied AI",
        "selo": "AI · DATA · WEB · AI · DATA · WEB · ",
        "falas": ["hi!", "splash!", "woohoo!"],
        "pilulas": [("dados", "Data Science"), ("visao", "Computer Vision"), ("web", "Web Development")],
        "sobre": "About me",
        "tecnologias": "Tech stack",
        "formacao": "Education",
        "experiencia": "Experience",
        "projetos": "Projects",
        "ver": "View on GitHub",
        "conversar": "Let’s talk?",
        "conversar_sub": "Find me on LinkedIn or send me an email.",
        "fala_contato": "Let’s talk?",
        "email": "Email",
        "portfolio": "Portfolio",
        "fala_trajetoria": "From aircraft maintenance to AI: it’s all here.",
        "fala_projetos": "Start with the fake news detector: I built the model, the API and the extension.",
        "titulo_trajetoria": "Education and experience",
    },
}

# cartelas de tecnologias: as mesmas do README, na mesma ordem
GRUPOS = [
    dict(chave="ia-dados", cor=LIME, larg=800, giro=-1.2, nome={"pt": "IA e dados", "en": "AI & data"},
         techs={l: ["Python", "Pandas", "NumPy", "TensorFlow", "NLP", "SQL", "MySQL", "Streamlit", "Power BI", "Excel"]
                for l in ("pt", "en")}),
    dict(chave="web", cor=PINK, larg=740, giro=1.4, nome={"pt": "Web", "en": "Web"},
         techs={"pt": ["JavaScript", "HTML", "CSS", "React", "Vite", "Node.js", "Express", "Flask", "APIs REST"],
                "en": ["JavaScript", "HTML", "CSS", "React", "Vite", "Node.js", "Express", "Flask", "REST APIs"]}),
    dict(chave="base", cor=SKY, larg=560, giro=-0.8, nome={"pt": "Base", "en": "Core"},
         techs={l: ["C++", "Git", "GitHub", "Linux"] for l in ("pt", "en")}),
]

# paradas da trajetória: os mesmos textos e a mesma ordem da antiga tabela de formação e experiência
TRAJETORIA = {
    "pt": [("Universidade de Brasília", "Engenharia de Software"),
           ("Residente em IA", "Residência em TIC 21 · Instituto Eldorado"),
           ("Instrutora de programação web", "Programadores do Futuro (IFCV)"),
           ("Estágio na ANEEL em IA", "ANEEL"),
           ("Projeto de IA para acessibilidade", "UnB · DACES (Diretoria de Acessibilidade)"),
           ("Estágio em Controle Técnico de Manutenção", "JF Aviation")],
    "en": [("University of Brasília (UnB)", "Software Engineering"),
           ("AI Resident", "TIC 21 Residency · Instituto Eldorado"),
           ("Web Programming Instructor", "Programadores do Futuro (IFCV)"),
           ("AI Intern at ANEEL", "Brazilian Electricity Regulatory Agency"),
           ("AI for Accessibility Project", "UnB · DACES (Accessibility Office)"),
           ("Technical Maintenance Control Intern", "JF Aviation")],
}

# nome, categoria, frase e tecnologias de cada projeto, nos dois idiomas
PROJETOS = [
    dict(
        arquivo="fake-news", faixa=VIO, letra=LIME, sombra=HOT, giro=2, inclina=1.6,
        pt=("Detector de Fake News", "IA aplicada",
            "Extensão do Chrome que indica se o texto da notícia aberta lembra mais as falsas ou as verdadeiras do Fake.br Corpus.",
            ["Python", "scikit-learn", "FastAPI", "Extensão do Chrome", "pytest"]),
        en=("Fake News Detector", "Applied AI",
            "Chrome extension that checks whether the article you have open reads more like the fake or the true news in the Fake.br Corpus.",
            ["Python", "scikit-learn", "FastAPI", "Chrome Extension", "pytest"]),
    ),
    dict(
        arquivo="resume-matcher", faixa=WHITE, letra=INK, sombra=HOT, giro=-2.5, inclina=-1.2,
        pt=("Resume Matcher AI", "IA aplicada",
            "Mede a compatibilidade entre um currículo e uma vaga com Bag of Words e similaridade de cosseno.",
            ["Python", "scikit-learn", "NLP"]),
        en=("Resume Matcher AI", "Applied AI",
            "Scores how well a resume matches a job posting using Bag of Words and cosine similarity.",
            ["Python", "scikit-learn", "NLP"]),
    ),
    dict(
        arquivo="gatos-cachorros", faixa="#2D5D7B", letra=WHITE, sombra=SKY, giro=-1.5, inclina=-1.8,
        pt=("Gatos vs. Cachorros", "Visão computacional",
            "CNN em TensorFlow que separa fotos de gatos e de cachorros.",
            ["Python", "TensorFlow", "CNN"]),
        en=("Cats vs. Dogs", "Computer Vision",
            "A TensorFlow CNN that tells photos of cats from photos of dogs.",
            ["Python", "TensorFlow", "CNN"]),
    ),
    dict(
        arquivo="chamados-ti", faixa="#7A1F3D", letra=WHITE, sombra=LIME, giro=1.5, inclina=1.1,
        pt=("Sistema de Chamados TI", "Full stack",
            "Front em React com Vite e API REST em Node.js com Express para abrir e listar chamados.",
            ["React", "Vite", "Node.js", "Express"]),
        en=("IT Ticket System", "Full stack",
            "React front end built with Vite and a Node.js and Express REST API for opening and listing support tickets.",
            ["React", "Vite", "Node.js", "Express"]),
    ),
    dict(
        arquivo="escolas", faixa=HOT, letra=INK, sombra=HOT, giro=-2, inclina=-0.9,
        pt=("Desempenho de Escolas", "Análise de dados",
            "Análise em Pandas com notas médias, evasão escolar e ranking das escolas.",
            ["Python", "Pandas"]),
        en=("School Performance Analysis", "Data Analysis",
            "Pandas analysis of average grades, school dropout and a ranking of the schools.",
            ["Python", "Pandas"]),
    ),
    dict(
        arquivo="titanic", faixa="#3E5BD8", letra=WHITE, sombra=VIO, giro=1, inclina=1.9,
        pt=("Dashboard Titanic", "Dados",
            "Dashboard em Streamlit com filtros, gráficos e uma árvore de decisão que prevê a sobrevivência.",
            ["Python", "Streamlit", "scikit-learn"]),
        en=("Titanic Dashboard", "Data",
            "Streamlit dashboard with filters, charts and a decision tree that predicts passenger survival.",
            ["Python", "Streamlit", "scikit-learn"]),
    ),
]


# ---------------------------------------------------------------- base
def baixar_fontes():
    PASTA_FONTES.mkdir(parents=True, exist_ok=True)
    for nome, pasta in FONTES.items():
        destino = PASTA_FONTES / nome
        if not destino.exists():
            url = f"https://raw.githubusercontent.com/google/fonts/main/ofl/{pasta}/{nome}"
            print("baixando", url)
            destino.write_bytes(urllib.request.urlopen(url).read())


def num(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def esc(t):
    return html.escape(t, quote=True)


class Fonte:
    def __init__(self, nome):
        caminho = PASTA_FONTES / nome
        self.hb = hb.Font(hb.Face(caminho.read_bytes()))
        self.tt = TTFont(caminho)
        self.gs = self.tt.getGlyphSet()
        self.upem = self.tt["head"].unitsPerEm
        self.ordem = self.tt.getGlyphOrder()
        self.cap = self.tt["OS/2"].sCapHeight / self.upem
        self.cmap = self.tt.getBestCmap()
        self.nome = nome

    def moldar(self, texto):
        faltam = [c for c in texto if ord(c) not in self.cmap]
        if faltam:
            raise ValueError(f"{self.nome} não tem {faltam}")
        buf = hb.Buffer()
        buf.add_str(texto)
        buf.guess_segment_properties()
        hb.shape(self.hb, buf, {"kern": True, "liga": True})
        return list(zip(buf.glyph_infos, buf.glyph_positions))

    def largura(self, texto, tam, espaco=0.0):
        g = self.moldar(texto)
        return sum(p.x_advance for _, p in g) * tam / self.upem + espaco * (len(g) - 1)

    def _desenhar(self, pen, texto, x, y, tam, ancora, espaco):
        g = self.moldar(texto)
        k = tam / self.upem
        w = self.largura(texto, tam, espaco)
        if ancora == "middle":
            x -= w / 2
        elif ancora == "end":
            x -= w
        for info, pos in g:
            t = Transform(k, 0, 0, -k, x + pos.x_offset * k, y - pos.y_offset * k)
            self.gs[self.ordem[info.codepoint]].draw(TransformPen(pen, t))
            x += pos.x_advance * k + espaco

    def caminho(self, texto, x, y, tam, ancora="start", espaco=0.0):
        pen = SVGPathPen(self.gs, ntos=num)
        self._desenhar(pen, texto, x, y, tam, ancora, espaco)
        return pen.getCommands()

    def caixa(self, texto, x, y, tam, ancora="start", espaco=0.0):
        """Retângulo real do desenho (xmin, ymin, xmax, ymax), com y para baixo."""
        pen = BoundsPen(self.gs)
        self._desenhar(pen, texto, x, y, tam, ancora, espaco)
        return pen.bounds

    def quebrar_igual(self, texto, tam, largura):
        """Como quebrar, mas com as linhas do mesmo tamanho possível (sem palavra sozinha no fim)."""
        n = len(self.quebrar(texto, tam, largura))
        lo, hi = largura * .3, largura
        for _ in range(30):
            meio = (lo + hi) / 2
            if len(self.quebrar(texto, tam, meio)) > n:
                lo = meio
            else:
                hi = meio
        return self.quebrar(texto, tam, hi)

    def quebrar(self, texto, tam, largura):
        linhas, atual = [], ""
        for palavra in texto.split():
            teste = f"{atual} {palavra}".strip()
            if atual and self.largura(teste, tam) > largura:
                linhas.append(atual)
                atual = palavra
            else:
                atual = teste
        if atual:
            linhas.append(atual)
        return linhas

    def circulo(self, texto, cx, cy, r, tam, inicio=-90):
        """Texto em volta de um círculo, no sentido horário, ocupando a volta inteira."""
        g = self.moldar(texto)
        k = tam / self.upem
        natural = sum(p.x_advance for _, p in g) * k
        espaco = (2 * math.pi * r - natural) / len(g)
        pen = SVGPathPen(self.gs, ntos=num)
        s = 0.0
        for info, pos in g:
            adv = pos.x_advance * k
            ang = math.radians(inicio) + (s + adv / 2) / r
            t = Transform().translate(cx, cy).rotate(ang).translate(-adv / 2, -r).scale(k, -k)
            self.gs[self.ordem[info.codepoint]].draw(TransformPen(pen, t))
            s += adv + espaco
        return pen.getCommands()


def svg(w, h, titulo, corpo, defs="", estilo=""):
    st = f"<style>{estilo}</style>" if estilo else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{num(w)}" height="{num(h)}" '
        f'viewBox="0 0 {num(w)} {num(h)}" role="img" aria-label="{esc(titulo)}">'
        f"<title>{esc(titulo)}</title>{st}<defs>{defs}</defs>{corpo}</svg>\n"
    )


def salvar(nome, conteudo):
    (SAIDA / nome).write_text(conteudo, encoding="utf-8")
    print(f"{nome:34} {len(conteudo.encode('utf-8')) / 1024:6.1f} KB")


def estrela(d, x, y, largura, cor, extra=""):
    return f'<path d="{d}" transform="translate({num(x)} {num(y)}) scale({num(largura / 100)})" fill="{cor}"{extra}/>'


def seta(x, y, lado, cor, traco=2.6):
    """Seta ↗ desenhada (a Poppins não tem esse caractere). (x, y) é o canto de baixo à esquerda."""
    return (
        f'<path d="M{num(x)} {num(y)}L{num(x + lado)} {num(y - lado)}M{num(x + lado * .25)} {num(y - lado)}'
        f'H{num(x + lado)}V{num(y - lado * .25)}" fill="none" stroke="{cor}" stroke-width="{traco}" '
        f'stroke-linecap="round" stroke-linejoin="round"/>'
    )


def xadrez_def(id_, q):
    return (
        f'<pattern id="{id_}" width="{2 * q}" height="{2 * q}" patternUnits="userSpaceOnUse">'
        f'<rect width="{2 * q}" height="{2 * q}" fill="{NAVY}"/><rect width="{q}" height="{q}" fill="{PINK}"/>'
        f'<rect x="{q}" y="{q}" width="{q}" height="{q}" fill="{PINK}"/></pattern>'
    )


# ---------------------------------------------------------------- adesivos tortos
def caixa_girada(caixa, ang):
    """Retângulo que contém a caixa girada em volta do próprio centro."""
    x0, y0, x1, y1 = caixa
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    xs, ys = [], []
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        xs.append(cx + (x - cx) * c - (y - cy) * s)
        ys.append(cy + (x - cx) * s + (y - cy) * c)
    return min(xs), min(ys), max(xs), max(ys)


def girado(conteudo, caixa, ang, margem=3):
    """Gira o desenho em volta do centro da caixa. Devolve (grupo, largura, altura) já com a margem."""
    cx, cy = (caixa[0] + caixa[2]) / 2, (caixa[1] + caixa[3]) / 2
    x0, y0, x1, y1 = caixa_girada(caixa, ang)
    w, h = math.ceil(x1 - x0 + 2 * margem), math.ceil(y1 - y0 + 2 * margem)
    g = (f'<g transform="translate({num(margem - x0)} {num(margem - y0)}) rotate({num(ang)} {num(cx)} {num(cy)})">'
         f'{conteudo}</g>')
    return g, w, h


def estrela_colada(x, y, largura, cor, traco=3):
    """Estrela de 4 pontas recortada como adesivo: borda branca, contorno ink e sombra."""
    k = largura / 100
    e = f'd="{E4}" transform="scale({num(k)})" stroke-linejoin="round"'
    return (f'<g transform="translate({num(x)} {num(y)})">'
            f'<g transform="translate(3 4)"><path {e} fill="#000" stroke="#000" stroke-width="{num(10 / k)}" opacity=".28"/></g>'
            f'<path {e} fill="#FFF" stroke="#FFF" stroke-width="{num(10 / k)}"/>'
            f'<path {e} fill="{cor}" stroke="{INK}" stroke-width="{num(traco / k)}"/></g>')


def asterisco_colado(x, y, r, cor):
    """Bolinha com um asterisco, recortada como adesivo."""
    tam = r * 2.6
    x0, y0, x1, y1 = italico.caixa("*", 0, 0, tam)
    ax, ay = x - (x0 + x1) / 2, y - (y0 + y1) / 2
    return (f'<circle cx="{num(x + 3)}" cy="{num(y + 4)}" r="{num(r + 5)}" fill="#000" opacity=".28"/>'
            f'<circle cx="{num(x)}" cy="{num(y)}" r="{num(r + 5)}" fill="#FFF"/>'
            f'<circle cx="{num(x)}" cy="{num(y)}" r="{num(r)}" fill="{cor}" stroke="{INK}" stroke-width="2.4"/>'
            f'<path d="{italico.caminho("*", ax, ay, tam)}" fill="{INK}"/>')


PISCA = (".pisca{animation:pisca 3.4s ease-in-out infinite}@keyframes pisca{50%{transform:scale(.72)}}"
         "@media (prefers-reduced-motion:reduce){.pisca{animation:none}}")


def brilhinho(d, x, y, w, cor, atraso=0.0):
    """Estrela que pisca devagar (some o efeito com movimento reduzido)."""
    return (f'<g transform="translate({num(x)} {num(y)})"><g class="pisca" style="animation-delay:{num(atraso)}s">'
            f'<path d="{d}" transform="scale({num(w / 100)})" fill="{cor}"/></g></g>')


def amostrar_trajeto(ini, segs, passo):
    """Pontos do trajeto a cada `passo` de comprimento: (x, y, nx, ny, d), com a normal à direita do sentido.

    Devolve também o comprimento total e o comprimento acumulado no fim de cada segmento.
    """
    densos, ant, marcas = [ini], ini, []
    for c1, c2, fim in segs:
        for j in range(1, 401):
            densos.append(bezier(ant, c1, c2, fim, j / 400))
        ant = fim
    acum = [0.0]
    for a, b in zip(densos, densos[1:]):
        acum.append(acum[-1] + math.dist(a, b))
    marcas = [acum[400 * (k + 1)] for k in range(len(segs))]
    total = acum[-1]

    def em(d):
        d = min(max(d, 0.0), total)
        j = min(max(bisect.bisect_left(acum, d), 1), len(acum) - 1)
        k = (d - acum[j - 1]) / ((acum[j] - acum[j - 1]) or 1)
        (ax, ay), (bx_, by_) = densos[j - 1], densos[j]
        return ax + (bx_ - ax) * k, ay + (by_ - ay) * k

    n = max(2, round(total / passo))
    pts = []
    for i in range(n + 1):
        d = total * i / n
        x, y = em(d)
        (x1, y1), (x2, y2) = em(d - .6), em(d + .6)
        m = math.hypot(x2 - x1, y2 - y1) or 1
        pts.append((x, y, -(y2 - y1) / m, (x2 - x1) / m, d))
    return pts, total, marcas, em


def faixas_afinando(pts, cabeca, w, cores, centro=0.0, frente=10, afina=40):
    """As faixas do rastro, paradas, já afinando até a cauda em `cabeca` (distância no trajeto).

    Cada faixa é um polígono: perto da cauda as faixas se juntam (escala .3) e o centro vai para `centro`,
    que é onde fica a ponta da cauda em relação ao trajeto (na normal à direita do sentido).
    """
    usados = [p for p in pts if p[4] <= cabeca + frente]
    out = ""
    for i, c in enumerate(cores):
        a, b = (i - 2.5) * w - .3, (i - 1.5) * w + .3
        cima, baixo = [], []
        for x, y, nx, ny, d in usados:
            u = min(max((cabeca + frente - d) / (frente + afina), 0), 1)
            m = u * u * (3 - 2 * u)
            f, c0 = .3 + .7 * m, centro * (1 - m)
            cima.append(f"{num(x + nx * (c0 + a * f))} {num(y + ny * (c0 + a * f))}")
            baixo.append(f"{num(x + nx * (c0 + b * f))} {num(y + ny * (c0 + b * f))}")
        out += f'<path d="M{"L".join(cima)}L{"L".join(reversed(baixo))}Z" fill="{c}"/>'
    return out


# ---------------------------------------------------------------- a Rafa
CAUDA ="M-104 -22C-122 -28 -140 -30 -150 -22C-146 -14 -130 -10 -106 -12Z"
CORPO = ("M112 8C126 -6 124 -44 96 -60C70 -78 8 -76 -32 -58C-70 -42 -100 -32 -124 -30L-130 -26"
         "C-130 -16 -118 -6 -100 0C-60 14 40 24 80 22C96 21 106 17 112 8Z")
LEME = "M-92 -34L-120 -84C-122 -90 -110 -92 -106 -86L-66 -40Z"
ASA = "M8 6L-48 44C-52 48 -40 50 -34 46L34 10Z"
BARRIGA = ("M112 8C106 17 96 21 80 22C40 24 -60 14 -100 0C-110 -3 -118 -8 -124 -14"
           "C-80 -6 20 6 70 4C92 3 106 2 112 8Z")


def defs_baleia(p):
    return (
        f'<g id="{p}sil"><path d="{CAUDA}"/><path d="{CORPO}"/><path d="{LEME}"/><path d="{ASA}"/>'
        f'<rect x="-30" y="22" width="40" height="18" rx="9"/></g>'
    )


def baleia(p, anim=None, espelhada=False):
    """A Rafa virada para a direita (o mesmo desenho do portfólio), com o centro do corpo em (0, 0).

    anim: animações SMIL de cada parte (cauda, asa, piscar, pupila, olho, feliz, boca, riso, boch).
    """
    a = anim or {}

    def g(k):
        return a.get(k, "")

    cauda = (f'<g>{g("cauda")}<path d="{CAUDA}" fill="{VIO}" stroke="{INK}" stroke-width="2.4" '
             f'stroke-linejoin="round"/></g>')
    rb = f"translate(-30 -24){' scale(-1 1)' if espelhada else ''}"
    olho = (
        f'<g transform="translate(82 -21)"><g>{g("piscar")}<g transform="translate(-82 21)"><g>{g("olho")}'
        f'<ellipse cx="82" cy="-21" rx="12.5" ry="14.5" fill="#FFF" stroke="{INK}" stroke-width="2.4"/>'
        f'<g>{g("pupila")}<circle cx="84" cy="-20" r="9" fill="{INK}"/><circle cx="88" cy="-25" r="3.8" fill="#FFF"/>'
        f'<circle cx="80" cy="-14" r="1.8" fill="#FFF"/></g></g></g></g></g>'
    )
    corpo = (
        cauda
        + f'<use href="#{p}sil" transform="translate(5 7)" fill="#000" stroke="#000" stroke-width="12" '
          f'stroke-linejoin="round" opacity=".25"/>'
        + f'<use href="#{p}sil" fill="#FFF" stroke="#FFF" stroke-width="13" stroke-linejoin="round"/>'
        + cauda
        + f'<path d="{LEME}" fill="{VIO}" stroke="{INK}" stroke-width="2.6" stroke-linejoin="round"/>'
        + f'<path d="{CORPO}" fill="{SKY}" stroke="{INK}" stroke-width="2.8" stroke-linejoin="round"/>'
        + f'<path d="{BARRIGA}" fill="{CREAM}"/>'
        + f'<path d="M-40 -4C-20 0 0 2 20 3M-40 2C-20 6 0 8 20 9" stroke="{PINK}" stroke-width="1.6" '
          f'stroke-linecap="round" fill="none"/>'
        + f'<ellipse cx="30" cy="-70" rx="5" ry="2" fill="{INK}" opacity=".55"/>'
        + '<path d="M-60 -52Q-30 -66 10 -68" stroke="#FFF" stroke-width="3" stroke-linecap="round" fill="none" opacity=".5"/>'
        + f'<path d="{RB}" transform="{rb}" fill="{CREAM}"/>'
        + f'<g>{g("asa")}<path d="{ASA}" fill="{VIO}" stroke="{INK}" stroke-width="2.4" stroke-linejoin="round"/>'
          f'<rect x="-30" y="22" width="40" height="18" rx="9" fill="{CREAM}" stroke="{INK}" stroke-width="2.4"/>'
          f'<ellipse cx="9" cy="31" rx="3.5" ry="7" fill="{INK}"/></g>'
        + f'<g opacity=".55">{g("boch")}<ellipse cx="64" cy="2" rx="11" ry="6" fill="{HOT}"/>'
          f'<path d="M58 -2l-3 4M63 -2l-3 4M68 -2l-3 4" stroke="#FFF" stroke-width="1.4" stroke-linecap="round" opacity=".8"/></g>'
        + olho
        + f'<path d="M71 -16Q82 -34 93 -16" fill="none" stroke="{INK}" stroke-width="3.2" stroke-linecap="round" '
          f'opacity="0">{g("feliz")}</path>'
        + f'<g transform="translate(-6 -2)">{g("boca")}<path d="M114 -1Q102 22 74 12Q98 12 114 -1Z" fill="{INK}" '
          f'stroke="{INK}" stroke-width="2" stroke-linejoin="round"/><ellipse cx="96" cy="12" rx="6" ry="3.2" fill="{HOT}"/></g>'
        + f'<g transform="translate(-6 -2)" opacity="0">{g("riso")}<path d="M116 -4Q104 34 70 12Q100 14 116 -4Z" '
          f'fill="{INK}" stroke="{INK}" stroke-width="2" stroke-linejoin="round"/>'
          f'<ellipse cx="95" cy="17" rx="8" ry="4.5" fill="{HOT}"/></g>'
    )
    return f'<g transform="scale(-1 1)">{corpo}</g>' if espelhada else corpo


def repetir(atributo, valores, dur, tipo=None, splines=None, extra=""):
    """Animação SMIL em laço."""
    if tipo:
        el = f'<animateTransform attributeName="transform" type="{tipo}"'
    else:
        el = f'<animate attributeName="{atributo}"'
    sp = f' calcMode="spline" keySplines="{";".join([splines] * (len(valores) - 1))}"' if splines else ""
    return f'{el} values="{";".join(valores)}" dur="{dur}s" repeatCount="indefinite"{sp}{extra}/>'


SENO = ".45 0 .55 1"


def anim_vida(piscadas=(), T=None, ciclo_piscar=4.2):
    """Cauda, asa, pupila e piscadas: o que deixa a baleia viva mesmo parada."""
    a = {
        "cauda": repetir("", ["-12 -106 -18", "12 -106 -18", "-12 -106 -18"], .9, "rotate", SENO),
        "asa": repetir("", ["-8 20 8", "8 20 8", "-8 20 8"], 1.8, "rotate", SENO),
        "pupila": repetir("", ["0 0", "2 -1", "2 -1", "-1 2", "-1 2", "0 0"], 5.2, "translate", SENO),
    }
    if T is None:  # piscada regular
        a["piscar"] = (f'<animateTransform attributeName="transform" type="scale" values="1 1;1 1;1 .08;1 1" '
                       f'keyTimes="0;.94;.97;1" dur="{ciclo_piscar}s" repeatCount="indefinite"/>')
    else:
        kt, vs = [0.0], ["1 1"]
        for t in piscadas:
            kt += [(t - .09) / T, t / T, (t + .09) / T]
            vs += ["1 1", "1 .08", "1 1"]
        kt.append(1.0)
        vs.append("1 1")
        a["piscar"] = (f'<animateTransform attributeName="transform" type="scale" values="{";".join(vs)}" '
                       f'keyTimes="{";".join(f"{k:.4f}" for k in kt)}" dur="{T}s" repeatCount="indefinite"/>')
    return a


def janelas(T, faixas, fora, dentro, prop="opacity", rampa=.15):
    """Valor `dentro` durante cada faixa (início, fim) de um laço de T segundos, `fora` no resto."""
    kt, vs = [0.0], [fora]
    for ini, fim in faixas:
        kt += [ini / T, (ini + rampa) / T, (fim - rampa) / T, fim / T]
        vs += [fora, dentro, dentro, fora]
    kt.append(1.0)
    vs.append(fora)
    kts = ";".join(f"{k:.4f}".rstrip("0").rstrip(".") or "0" for k in kt)
    return f'<animate attributeName="{prop}" values="{";".join(vs)}" keyTimes="{kts}" dur="{T}s" repeatCount="indefinite"/>'


# ---------------------------------------------------------------- curvas
def bezier(p0, p1, p2, p3, t):
    u = 1 - t
    return (u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
            u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1])


def comprimento(p0, p1, p2, p3, n=600):
    total, ant = 0.0, p0
    for i in range(1, n + 1):
        q = bezier(p0, p1, p2, p3, i / n)
        total += math.dist(ant, q)
        ant = q
    return total


def trajeto(inicio, segmentos):
    """Devolve o atributo d e o comprimento acumulado ao fim de cada segmento."""
    d = f"M{num(inicio[0])} {num(inicio[1])}"
    acum, ant, marcas = 0.0, inicio, []
    for c1, c2, fim in segmentos:
        d += f"C{num(c1[0])} {num(c1[1])} {num(c2[0])} {num(c2[1])} {num(fim[0])} {num(fim[1])}"
        acum += comprimento(ant, c1, c2, fim)
        marcas.append(acum)
        ant = fim
    return d, marcas


# ---------------------------------------------------------------- fontes
baixar_fontes()
SAIDA.mkdir(parents=True, exist_ok=True)
bungee = Fonte("Bungee-Regular.ttf")
pinyon = Fonte("PinyonScript-Regular.ttf")
medio = Fonte("Poppins-Medium.ttf")
semi = Fonte("Poppins-SemiBold.ttf")
bold = Fonte("Poppins-Bold.ttf")
extra = Fonte("Poppins-ExtraBold.ttf")
italico = Fonte("Poppins-ExtraBoldItalic.ttf")
RB = bungee.caminho("RB", 0, 0, 20, "middle")


def balao(texto, x, y, tam=23, fonte=None):
    """Balão de fala com o canto de baixo à esquerda em (x, y)."""
    f = fonte or extra
    h, pad = tam * 1.9, tam * .62
    w = f.largura(texto, tam) + 2 * pad
    base = y - h / 2 + f.cap * tam / 2
    return (
        f'<rect x="{num(x + 3)}" y="{num(y - h + 3)}" width="{num(w)}" height="{num(h)}" rx="13" fill="{INK}"/>'
        f'<rect x="{num(x)}" y="{num(y - h)}" width="{num(w)}" height="{num(h)}" rx="13" fill="{CREAM}" '
        f'stroke="{INK}" stroke-width="2.2"/>'
        f'<path d="{f.caminho(texto, x + w / 2, base, tam, "middle")}" fill="{INK}"/>'
    )


# ---------------------------------------------------------------- banner do topo
def banner(lang):
    t = TEXTOS[lang]
    W, H, Q = 1280, 620, 16
    y0, y1 = 2 * Q, H - 2 * Q

    # título em Bungee com as duas sombras deslocadas do portfólio
    tam = 140
    esp = tam * .01
    l1, l2 = "RAFAELLA", "BORGES"
    larg = bungee.largura(l1, tam, esp)
    cap = bungee.cap * tam
    b1 = y0 + 84 + cap
    b2 = b1 + tam * .9
    sh = tam / 30
    nome = bungee.caminho(l1, W / 2, b1, tam, "middle", esp) + bungee.caminho(l2, W / 2, b2, tam, "middle", esp)
    titulo = "".join(f'<use href="#nome" transform="translate({num(dx)} {num(dx)})" fill="{cor}"/>'
                     for dx, cor in ((2 * sh, NAVY), (sh, HOT), (0, LIME)))

    sub_tam = 38
    b3 = b2 + 72
    sub = f'<path d="{bold.caminho(t["subtitulo"], W / 2, b3, sub_tam, "middle")}" fill="{LIME}"/>'

    # fitas diagonais nos cantos
    def fita(cx, cy, ang, cor, texto):
        tm = 24
        return (
            f'<g transform="translate({cx} {cy}) rotate({ang})">'
            f'<rect x="-340" y="-19" width="680" height="50" fill="#000" fill-opacity=".35"/>'
            f'<rect x="-340" y="-25" width="680" height="50" fill="{cor}"/>'
            f'<path d="{bold.caminho(texto, 0, bold.cap * tm / 2, tm, "middle")}" fill="{INK}"/></g>'
        )

    cantos = fita(140, 110, -24, HOT, t["canto"]) + fita(W - 140, 114, 30, LIME, "Rafaella Borges")

    # selo azul: o anel de texto gira em volta da estrela
    sx, sy, sr = W / 2 + larg / 2 + 82, b2 - 40, 84
    k = sr / 58
    selo = (
        f'<g transform="translate({num(sx)} {num(sy)})">'
        f'<circle r="{sr}" fill="{SKY}"/><circle r="{num(34 * k)}" fill="{CREAM}"/>'
        f'<g class="gira"><path d="{bold.circulo(t["selo"], 0, 0, 44 * k, 11.5 * k)}" fill="{NAVY}"/></g>'
        f'<path d="{E4}" transform="scale({num(0.42 * 34 * 2 * k / 100)})" fill="{HOT}" stroke="{INK}" '
        f'stroke-width="5" stroke-linejoin="round"/></g>'
    )

    def brilho(d, x, y, w, cor, atraso):
        return (f'<g transform="translate({num(x)} {num(y)})"><g class="pisca" style="animation-delay:{atraso}s">'
                f'<path d="{d}" transform="scale({num(w / 100)})" fill="{cor}"/></g></g>')

    estrelas = (
        brilho(E8, 122, 300, 72, LILAS, 0)
        + brilho(E4, sx + 66, sy + 100, 80, HOT, -1.6)
        + brilho(E4, 96, y1 - 70, 40, PINK, -.8)
        + brilho(E4, 290, b2 - 6, 24, CREAM, -2.4)
    )

    # ---- o voo da Rafa (SMIL). Tudo segue o mesmo trajeto, que é o da ponta da cauda.
    T = 12.0
    s = .6
    ini = (-320, 505)
    segs = [((-80, 468), (160, 560), (420, 526)),
            ((640, 496), (820, 520), (960, 520)),  # pousa aqui, com a tangente na horizontal
            ((1090, 520), (1190, 468), (1350, 452)),
            ((1510, 436), (1720, 446), (1960, 432))]
    caminho_voo, marcas = trajeto(ini, segs)
    d1, tot = marcas[1], marcas[-1]
    k1 = d1 / tot
    t1, t2, t3 = 3.0, 7.4, 9.4  # chega, sai, some
    kt = f"0;{t1 / T:.4f};{t2 / T:.4f};{t3 / T:.4f};1"
    curvas = [(.2, .7, .3, 1), (0, 0, 1, 1), (.6, 0, .9, .5), (0, 0, 1, 1)]
    splines = ";".join(" ".join(f"{v:g}" for v in c) for c in curvas)
    tempo = f'dur="{T}s" repeatCount="indefinite" keyTimes="{kt}" calcMode="spline" keySplines="{splines}"'
    mov = f'<animateMotion path="{caminho_voo}" keyPoints="0;{k1:.4f};{k1:.4f};1;1" {tempo}'

    # rastro: cinco faixas (o mesmo trajeto deslocado na vertical) com um tracejado que termina logo atrás da cauda
    L, faixa_w = 560, 6.4
    cores = [LIME, SKY, HOT, PINK, VIO]
    # bico: um funil curto que viaja com a baleia. As faixas saem juntas da cauda, abrem até a largura do
    # rastro em BA unidades e seguram essa largura por BS; o rastro termina no meio desse trecho, escondido.
    BA, BS = 40, 8
    fim_rastro = BA + BS / 2
    ofs = [L + fim_rastro - d for d in (0, d1, d1, tot, tot)]
    desloc = f'<animate attributeName="stroke-dashoffset" values="{";".join(num(o) for o in ofs)}" {tempo}/>'

    def rastro(animado):
        out = ""
        for i, c in enumerate(cores):
            dy = (i - 2) * faixa_w
            off = ofs[0] if animado else ofs[1]
            out += (f'<path d="{caminho_voo}" transform="translate(0 {num(dy)})" fill="none" stroke="{c}" '
                    f'stroke-width="{num(faixa_w + .6)}" stroke-dasharray="{L} 99999" stroke-dashoffset="{num(off)}">'
                    f'{desloc if animado else ""}</path>')
        return out

    # O bico não gira com a baleia: aponta da cauda para o fim do rastro (a corda do trajeto) e desloca as
    # faixas na vertical, como o rastro. Assim as duas partes se encontram sem degrau mesmo nas curvas.
    # O ângulo muda ao longo do voo, então é calculado em amostras com o mesmo ritmo do animateMotion.
    pontos, acum = [ini], [0.0]
    ant = ini
    for c1, c2, fim in segs:
        for j in range(1, 601):
            q = bezier(ant, c1, c2, fim, j / 600)
            acum.append(acum[-1] + math.dist(pontos[-1], q))
            pontos.append(q)
        ant = fim

    def no_trajeto(dist):
        if dist <= 0:  # antes do início: segue a tangente de saída
            (ax, ay), (bx_, by_) = pontos[0], pontos[1]
            k = dist / (acum[1] or 1)
            return ax + (bx_ - ax) * k, ay + (by_ - ay) * k
        j = min(bisect.bisect_left(acum, dist), len(acum) - 1)
        k = (dist - acum[j - 1]) / ((acum[j] - acum[j - 1]) or 1)
        (ax, ay), (bx_, by_) = pontos[j - 1], pontos[j]
        return ax + (bx_ - ax) * k, ay + (by_ - ay) * k

    def ritmo(c, p):
        """keySpline de SMIL: acha o parâmetro em que x vale p e devolve y."""
        lo, hi = 0.0, 1.0
        for _ in range(40):
            m = (lo + hi) / 2
            if 3 * (1 - m) ** 2 * m * c[0] + 3 * (1 - m) * m * m * c[2] + m ** 3 < p:
                lo = m
            else:
                hi = m
        m = (lo + hi) / 2
        return 3 * (1 - m) ** 2 * m * c[1] + 3 * (1 - m) * m * m * c[3] + m ** 3

    def distancia(tt):
        tempos, dists = (0, t1, t2, t3, T), (0, d1, d1, tot, tot)
        for j in range(4):
            if tt <= tempos[j + 1]:
                p = (tt - tempos[j]) / (tempos[j + 1] - tempos[j])
                return dists[j] + (dists[j + 1] - dists[j]) * ritmo(curvas[j], p)
        return tot

    def quadro(dist):
        """Ângulo da corda (graus) e escala em x para skewY(ang) scale(esc 1)."""
        (ax, ay), (bx_, by_) = no_trajeto(dist), no_trajeto(dist - fim_rastro)
        ang = math.atan2(ay - by_, ax - bx_)
        return math.degrees(ang), math.hypot(ax - bx_, ay - by_) / fim_rastro * math.cos(ang)

    def bico_animado(amostras=240):
        q = [quadro(distancia(j * T / amostras)) for j in range(amostras + 1)]
        rep = f'dur="{T}s" repeatCount="indefinite"'
        return (f'<g>{mov}/>'
                f'<g><animateTransform attributeName="transform" type="skewY" values="{";".join(f"{a:.3f}" for a, _ in q)}" {rep}/>'
                f'<g><animateTransform attributeName="transform" type="scale" values="{";".join(f"{e:.4f} 1" for _, e in q)}" {rep}/>'
                f'{bico()}</g></g></g>')

    def bico_parado():
        a, e = quadro(d1)
        return f'<g transform="translate(960 520) skewY({a:.3f}) scale({e:.4f} 1)">{bico()}</g>'

    def bico():
        """Faixas com x para a frente e a cauda em 0, de baixo da cauda até a junção com o rastro."""
        frente = 12
        xs = [frente - k * 2 for k in range((frente + BA) // 2 + 1)] + [-(BA + BS)]

        def forma(x):
            u = min(max((frente - x) / (frente + BA), 0), 1)
            m = u * u * (3 - 2 * u)
            return .3 + .7 * m, -2.5 * (1 - m)  # escala da largura e centro (a ponta da cauda fica um pouco acima)

        out = ""
        for i, c in enumerate(cores):
            a, b = (i - 2.5) * faixa_w - .3, (i - 1.5) * faixa_w + .3
            cima, baixo = [], []
            for x in xs:
                f, yc = forma(x)
                cima.append(f"{num(x)} {num(yc + a * f)}")
                baixo.append(f"{num(x)} {num(yc + b * f)}")
            out += f'<path d="M{"L".join(cima)}L{"L".join(reversed(baixo))}Z" fill="{c}"/>'
        return out

    # gotas do splash, saindo do espiráculo
    rnd = random.Random(7)
    ts, vida = 5.3, 1.1
    gotas = ""
    for i in range(12):
        ang = -math.pi / 2 + (i / 11 - .5) * 1.6
        v = 190 + rnd.random() * 90
        vx, vy = math.cos(ang) * v, math.sin(ang) * v
        r = 7 + rnd.random() * 6
        passos = [j / 6 * vida for j in range(7)]
        pts = [f"{num(30 + vx * p)} {num(-72 + vy * p + 240 * p * p)}" for p in passos]
        kts = [0] + [(ts + p) / T for p in passos] + [1]
        vals = ["30 -72"] + pts + [pts[-1]]
        kts_s = ";".join(f"{x:.4f}" for x in kts)
        gotas += (
            f'<circle r="{num(r)}" fill="{SKY}" stroke="#FFF" stroke-width="2.4" opacity="0">'
            f'<animateTransform attributeName="transform" type="translate" values="{";".join(vals)}" '
            f'keyTimes="{kts_s}" dur="{T}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;0;1;0;0" keyTimes="0;{(ts - .01) / T:.4f};{ts / T:.4f};'
            f'{(ts + vida) / T:.4f};1" dur="{T}s" repeatCount="indefinite"/></circle>'
        )

    # linhas de velocidade na saída
    linhas = ""
    for i in range(5):
        yy = -60 + i * 30
        xa = -180 - 24 * (i % 2)
        xb = xa - (80 + 48 * (i % 3))
        linhas += f'<line x1="{xa}" y1="{yy}" x2="{xb}" y2="{yy}" stroke="{PINK}" stroke-width="5" stroke-linecap="round"/>'
    linhas = f'<g opacity="0">{janelas(T, [(t2, t3)], "0", ".85", rampa=.3)}{linhas}</g>'

    rindo = [(ts, ts + 1.0), (t2 - .1, t3)]
    vida_anim = anim_vida(piscadas=(1.9, 4.6, 6.8), T=T)
    vida_anim.update({
        "olho": janelas(T, rindo, "1", "0", rampa=.08),
        "feliz": janelas(T, rindo, "0", "1", rampa=.08),
        "boca": janelas(T, rindo, "1", "0", rampa=.08),
        "riso": janelas(T, rindo, "0", "1", rampa=.08),
        "boch": janelas(T, rindo, ".55", "1", rampa=.2),
    })

    def corpo_baleia(anim):
        return f'<g transform="scale({s}) translate(150 18)">{baleia("b", anim)}{gotas if anim else ""}{linhas if anim else ""}</g>'

    bx, by = 112, -48  # canto do balão em relação à cauda
    f1, f2, f3 = t["falas"]
    baloes = (
        f'<g opacity="0">{janelas(T, [(t1 + .1, t1 + 1.7)], "0", "1")}{balao(f1, bx, by)}</g>'
        f'<g opacity="0">{janelas(T, [(ts, ts + 1.3)], "0", "1")}{balao(f2, bx, by)}</g>'
        f'<g opacity="0">{janelas(T, [(t2, t2 + 1.5)], "0", "1")}{balao(f3, bx, by)}</g>'
    )
    flutua = repetir("", ["0 0", "0 -5", "0 0", "0 5", "0 0"], 2.6, "translate", SENO)
    mascara = (
        f'<radialGradient id="fade"><stop offset="0" stop-color="#FFF"/><stop offset=".3" stop-color="#FFF" '
        f'stop-opacity=".85"/><stop offset="1" stop-color="#FFF" stop-opacity="0"/></radialGradient>'
        f'<mask id="somir" maskUnits="userSpaceOnUse" x="-700" y="0" width="3400" height="{H}">'
        f'<circle r="{L}" fill="url(#fade)">{mov}/></circle></mask>'
        f'<mask id="somir2" maskUnits="userSpaceOnUse" x="-700" y="0" width="3400" height="{H}">'
        f'<circle cx="960" cy="520" r="{L * .8}" fill="url(#fade)"/></mask>'
    )
    voo = (
        f'<g id="voo"><g>{flutua}'
        f'<g mask="url(#somir)">{rastro(True)}{bico_animado()}</g>'
        f'<g>{mov} rotate="auto"/>{corpo_baleia(vida_anim)}</g>'
        f'<g>{mov}/>{baloes}</g></g></g>'
    )
    # versão parada, para quem pediu menos movimento no sistema
    parada = (
        f'<g id="parada"><g mask="url(#somir2)">{rastro(False)}{bico_parado()}</g>'
        f'<g transform="translate(960 520)">{corpo_baleia(None)}{balao(f1, bx, by)}</g></g>'
    )

    defs = (
        f'<clipPath id="borda"><rect width="{W}" height="{H}" rx="28"/></clipPath>'
        f'<clipPath id="meio"><rect y="{y0}" width="{W}" height="{y1 - y0}"/></clipPath>'
        f'<linearGradient id="ceu" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{NIGHT}"/>'
        f'<stop offset=".55" stop-color="#16102F"/><stop offset="1" stop-color="{PLUM}"/></linearGradient>'
        + xadrez_def("xadrez", Q)
        + f'<path id="nome" d="{nome}"/>'
        + defs_baleia("b")
        + mascara
    )
    estilo = (
        "#parada{display:none}"
        ".gira{animation:gira 28s linear infinite}@keyframes gira{to{transform:rotate(360deg)}}"
        ".pisca{animation:pisca 3.4s ease-in-out infinite}@keyframes pisca{50%{transform:scale(.72)}}"
        "@media (prefers-reduced-motion:reduce){#voo{display:none}#parada{display:inline}.gira,.pisca{animation:none}}"
    )
    corpo = (
        f'<g clip-path="url(#borda)"><rect width="{W}" height="{H}" fill="url(#ceu)"/>'
        f'<g clip-path="url(#meio)">{cantos}{estrelas}</g>{titulo}{selo}{sub}'
        f'<g clip-path="url(#meio)">{voo}{parada}</g>'
        f'<rect width="{W}" height="{2 * Q}" fill="url(#xadrez)"/>'
        f'<rect y="{H - 2 * Q}" width="{W}" height="{2 * Q}" fill="url(#xadrez)"/></g>'
    )
    tit = {"pt": "Rafaella Borges: Engenharia de Software e IA aplicada",
           "en": "Rafaella Borges: Software Engineering and Applied AI"}[lang]
    salvar(f"header-{lang}.svg", svg(W, H, tit, corpo, defs, estilo))


# ---------------------------------------------------------------- a baleia sozinha
def baleia_sozinha():
    W, H = 340, 200
    vida = anim_vida()
    corpo = (
        f'<g id="viva"><g transform="translate(176 112)"><g>'
        f'{repetir("", ["0 0", "0 -6", "0 0", "0 6", "0 0"], 2.6, "translate", SENO)}{baleia("b", vida)}</g></g></g>'
        f'<g id="parada"><g transform="translate(176 112)">{baleia("b")}</g></g>'
    )
    estilo = "#parada{display:none}@media (prefers-reduced-motion:reduce){#viva{display:none}#parada{display:inline}}"
    salvar("baleia.svg", svg(W, H, "Rafa, a baleia-avião do portfólio", corpo, defs_baleia("b"), estilo))


# ---------------------------------------------------------------- faixa xadrez
def divisor():
    W, H, Q = 1280, 40, 20
    corpo = f'<rect width="{W}" height="{H}" rx="10" fill="url(#x)"/>'
    salvar("divisor-xadrez.svg", svg(W, H, "Faixa xadrez rosa e azul-marinho", corpo, xadrez_def("x", Q)))


# ---------------------------------------------------------------- pílulas
def bandeira(x, y, w, h, pais, id_):
    if pais == "us":
        desenho = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#FFF"/>'
        desenho += "".join(f'<rect x="{x}" y="{num(y + i * h / 13)}" width="{w}" height="{num(h / 13)}" fill="#B22234"/>'
                           for i in range(0, 13, 2))
        cw, ch = w * .44, h * 7 / 13
        desenho += f'<rect x="{x}" y="{y}" width="{num(cw)}" height="{num(ch)}" fill="#3C3B6E"/>'
        desenho += "".join(f'<circle cx="{num(x + cw * (i + .5) / 3)}" cy="{num(y + ch * (j + .5) / 3)}" r=".75" fill="#FFF"/>'
                           for i in range(3) for j in range(3))
    else:
        cx, cy = x + w / 2, y + h / 2
        desenho = (
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#009C3B"/>'
            f'<path d="M{num(x + w * .09)} {num(cy)}L{num(cx)} {num(y + h * .1)}L{num(x + w * .91)} {num(cy)}'
            f'L{num(cx)} {num(y + h * .9)}Z" fill="#FFDF00"/>'
            f'<circle cx="{num(cx)}" cy="{num(cy)}" r="{num(h * .25)}" fill="#002776"/>'
            f'<path d="M{num(cx - h * .24)} {num(cy - h * .04)}Q{num(cx)} {num(cy - h * .12)} {num(cx + h * .24)} '
            f'{num(cy + h * .06)}" fill="none" stroke="#FFF" stroke-width=".9"/>'
        )
    return (
        f'<clipPath id="{id_}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3"/></clipPath>'
        f'<g clip-path="url(#{id_})">{desenho}</g>'
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="none" stroke="{INK}" stroke-width="1.4"/>'
    )


def idioma(pais, texto, ativo):
    tam, h, padl, padr, S = 17, 44, 15, 20, 4
    fw, fh = 26, 18
    tw = bold.largura(texto, tam)
    w = padl + fw + 10 + tw + padr
    fundo = LIME if ativo else WHITE
    base = 1 + h / 2 + bold.cap * tam / 2
    corpo = (
        f'<rect x="{S + 1}" y="{S + 1}" width="{num(w)}" height="{h}" rx="{h / 2}" fill="{INK}"/>'
        f'<rect x="1" y="1" width="{num(w)}" height="{h}" rx="{h / 2}" fill="{fundo}" stroke="{INK}" stroke-width="2"/>'
        + bandeira(1 + padl, 1 + (h - fh) / 2, fw, fh, pais, "f")
        + f'<path d="{bold.caminho(texto, 1 + padl + fw + 10, base, tam)}" fill="{INK}"/>'
    )
    nome = f"idioma-{'en' if pais == 'us' else 'pt'}{'-atual' if ativo else ''}.svg"
    salvar(nome, svg(math.ceil(w + S + 2), h + S + 2, texto, corpo))


def pilula_topo(lang, chave, texto):
    tam, h, pad = 16, 38, 17
    w = semi.largura(texto, tam) + 2 * pad
    base = 1.5 + h / 2 + semi.cap * tam / 2
    corpo = (
        f'<rect x="1.5" y="1.5" width="{num(w)}" height="{h}" rx="{h / 2}" fill="{NAVY}" stroke="{PINK}" stroke-width="2.4"/>'
        f'<path d="{semi.caminho(texto, 1.5 + w / 2, base, tam, "middle")}" fill="{PINK}"/>'
    )
    salvar(f"pilula-{chave}-{lang}.svg", svg(math.ceil(w + 3), h + 3, texto, corpo))


# ---------------------------------------------------------------- títulos das seções
def rotulo_desenho(texto, fundo, sombra, enfeite=None, tam=34, asterisco=True):
    """Adesivo de título com o canto de cima à esquerda em (0, 0). Devolve (desenho, caixa, largura, altura).

    enfeite: (tipo, cor, canto), com tipo "estrela" ou "asterisco" e canto "sd", "se", "id" ou "ie"
    (superior/inferior, direito/esquerdo). Ele fica colado saindo da borda.
    """
    k = tam / 34
    at, h, pad, S, rx = 21 * k, 62 * k, 26 * k, 6 * k, 18 * k
    tw = italico.largura(texto, tam)
    w = pad + tw + pad + ((2 + italico.largura("*", at) - 4) * k if asterisco else 0)
    base = h / 2 + italico.cap * tam / 2
    d = (f'<rect x="{num(S)}" y="{num(S)}" width="{num(w)}" height="{num(h)}" rx="{num(rx)}" fill="{sombra}"/>'
         f'<rect width="{num(w)}" height="{num(h)}" rx="{num(rx)}" fill="{fundo}" stroke="{INK}" stroke-width="2.4"/>'
         f'<path d="{italico.caminho(texto, pad, base, tam)}" fill="{INK}"/>')
    if asterisco:
        d += f'<path d="{italico.caminho("*", pad + tw + 2 * k, base - tam * .36, at)}" fill="{INK}"/>'
    caixa = [-1.5, -1.5, w + S, h + S]
    if enfeite:
        tipo, cor, canto = enfeite
        ex = w - 8 if canto[1] == "d" else 8
        ey = 4 if canto[0] == "s" else h - 4
        if tipo == "estrela":
            d += estrela_colada(ex, ey, 46, cor)
            r = .48 * 46 + 6
        else:
            d += asterisco_colado(ex, ey, 17, cor)
            r = 17 + 6
        caixa = [min(caixa[0], ex - r), min(caixa[1], ey - r), max(caixa[2], ex + r + 3), max(caixa[3], ey + r + 4)]
    return d, caixa, w, h


def rotulo(lang, chave, fundo, sombra, giro, enfeite=None):
    texto = TEXTOS[lang][chave]
    d, caixa, _, _ = rotulo_desenho(texto, fundo, sombra, enfeite)
    g, w, h = girado(d, caixa, giro)
    salvar(f"titulo-{chave}-{lang}.svg", svg(w, h, texto, g))


def rotulo_sobre(lang):
    tam, S = 74, 7
    nome = "Rafaella Borges"
    x0, ya, x1, yb = pinyon.caixa(nome, 0, 0, tam)
    padx, pady = 34, 22
    topo = 26  # espaço para a etiqueta que fica por cima da borda
    w = (x1 - x0) + 2 * padx
    h = (yb - ya) + 2 * pady
    tx, ty = 1 - x0 + padx, topo + 1 - ya + pady
    etq = TEXTOS[lang]["sobre"]
    et_tam, et_h, et_pad = 19, 38, 16
    et_w = bold.largura(etq, et_tam) + 2 * et_pad
    corpo = (
        f'<rect x="{S + 1}" y="{topo + S + 1}" width="{num(w)}" height="{num(h)}" rx="22" fill="{HOT}"/>'
        f'<rect x="1" y="{topo + 1}" width="{num(w)}" height="{num(h)}" rx="22" fill="{NAVY}" stroke="{INK}" stroke-width="2.4"/>'
        f'<path d="{pinyon.caminho(nome, tx, ty, tam)}" fill="{PINK}"/>'
        f'<g transform="translate(26 {topo - 6}) rotate(5)">'
        f'<rect x="3" y="{-et_h / 2 + 3}" width="{num(et_w)}" height="{et_h}" rx="{et_h / 2}" fill="{INK}"/>'
        f'<rect y="{-et_h / 2}" width="{num(et_w)}" height="{et_h}" rx="{et_h / 2}" fill="{LIME}" stroke="{INK}" stroke-width="2"/>'
        f'<path d="{bold.caminho(etq, et_w / 2, bold.cap * et_tam / 2, et_tam, "middle")}" fill="{INK}"/></g>'
    )
    g, gw, gh = girado(corpo, (-2, -2, w + S + 2, topo + h + S + 2), -3)
    salvar(f"titulo-sobre-{lang}.svg", svg(gw, gh, f"{etq}: {nome}", g))


# ---------------------------------------------------------------- fitas do sumário de projetos
def fitas(lang):
    t = TEXTOS[lang]
    W = 1280
    tam_t = 104
    x0, ya, x1, yb = pinyon.caixa(t["projetos"], W / 2, 0, tam_t, "middle")
    base_t = 34 - ya
    topo_fitas = base_t + yb + 46
    fh, passo, tam = 54, 64, 26
    H = math.ceil(topo_fitas + passo * 5 + fh + 40)
    estilo = ""
    corpo = ""
    defs = ""
    for i, p in enumerate(PROJETOS):
        nome = p[lang][0]
        cy = topo_fitas + fh / 2 + i * passo
        est = 13
        unidade = est + 18 + bold.largura(nome, tam) + 34
        reps = math.ceil((W + 300) / unidade) + 2
        # o nome é desenhado uma vez e repetido com <use>
        defs += (f'<g id="n{i}"><path d="{E4}" transform="translate({num(est / 2)} 0) scale({num(est / 50)})"/>'
                 f'<path d="{bold.caminho(nome, est + 18, bold.cap * tam / 2, tam)}"/></g>')
        txt = "".join(f'<use href="#n{i}" x="{num(j * unidade)}"/>' for j in range(reps))
        txt = f'<g fill="{p["letra"]}">{txt}</g>'
        dur = 26 + i * 3
        estilo += f".c{i}{{animation:c{i} {dur}s linear infinite}}@keyframes c{i}{{to{{transform:translateX(-{num(unidade)}px)}}}}"
        quad = fh
        corpo += (
            f'<g transform="translate({W / 2} {num(cy)}) rotate({p["giro"]})">'
            f'<rect x="-760" y="{-fh / 2 + 6}" width="1520" height="{fh}" fill="#000" fill-opacity=".35"/>'
            f'<rect x="-760" y="{-fh / 2}" width="1520" height="{fh}" fill="{p["faixa"]}"/>'
            f'<g transform="translate({num(-W / 2 + quad + 30)} 0)"><g class="c{i}">{txt}</g></g>'
            f'<rect x="{-W / 2 - 40}" y="{-fh / 2}" width="{quad + 40 + 6}" height="{fh}" fill="{p["letra"]}"/>'
            f'<path d="{E4}" transform="translate({num(-W / 2 + quad / 2 + 4)} 0) scale(.42)" fill="{p["faixa"]}"/>'
            f'</g>'
        )
    estilo += "@media (prefers-reduced-motion:reduce){[class^=c]{animation:none}}"
    defs += f'<clipPath id="borda"><rect width="{W}" height="{H}" rx="28"/></clipPath>'
    fundo = (
        f'<rect width="{W}" height="{H}" fill="#120E2A"/>'
        + estrela(E4, 110, 70, 34, LILAS) + estrela(E4, W - 120, 92, 22, PINK) + estrela(E8, W - 190, 52, 26, HOT)
    )
    titulo = f'<path d="{pinyon.caminho(t["projetos"], W / 2, base_t, tam_t, "middle")}" fill="{SKY}"/>'
    corpo = f'<g clip-path="url(#borda)">{fundo}{titulo}{corpo}</g>'
    salvar(f"fitas-projetos-{lang}.svg", svg(W, H, t["projetos"], corpo, defs, estilo))


# ---------------------------------------------------------------- cartões dos projetos
def medir_cartao(lang, p):
    nome, cat, frase, techs = p[lang]
    W, S, pad = 800, 12, 44
    larg = W - S - 4 - 2 * pad
    linhas_nome = extra.quebrar(nome, 44, larg)
    linhas = medio.quebrar(frase, 26, larg)
    # pílulas de tecnologia em linhas
    tam_p, ph, gap = 20, 38, 10
    filas, fila, x = [], [], 0
    for tec in techs:
        w = semi.largura(tec, tam_p) + 32
        if fila and x + w > larg:
            filas.append(fila)
            fila, x = [], 0
        fila.append((tec, w))
        x += w + gap
    filas.append(fila)
    topo = pad + 36 + 26 + len(linhas_nome) * 52 + 10 + len(linhas) * 38
    baixo = len(filas) * (ph + gap) - gap + 26 + 50 + 6 + 40
    return dict(linhas_nome=linhas_nome, linhas=linhas, filas=filas, topo=topo, baixo=baixo)


def cartao(lang, p, H):
    nome, cat, frase, techs = p[lang]
    m = medir_cartao(lang, p)
    W, S, pad = 800, 12, 44
    cw, ch = W - S - 4, H - S - 4
    x0 = 2 + pad
    # etiqueta da categoria
    et_tam, et_h = 18, 34
    et_w = bold.largura(cat, et_tam) + 28
    y = 2 + pad
    partes = [
        f'<rect x="{2 + S}" y="{2 + S}" width="{cw}" height="{ch}" rx="40" fill="{p["sombra"]}"/>',
        f'<rect x="2" y="2" width="{cw}" height="{ch}" rx="40" fill="{CREAM}"/>',
        f'<g clip-path="url(#c)">' + estrela(E4, cw - 112, ch - 104, 190, PINK, ' opacity=".45"') + "</g>",
        f'<rect x="2" y="2" width="{cw}" height="{ch}" rx="40" fill="none" stroke="{INK}" stroke-width="3"/>',
        f'<rect x="{x0}" y="{y}" width="{num(et_w)}" height="{et_h}" rx="{et_h / 2}" fill="{INK}"/>',
        f'<path d="{bold.caminho(cat, x0 + et_w / 2, y + et_h / 2 + bold.cap * et_tam / 2, et_tam, "middle")}" fill="{PINK}"/>',
    ]
    y += et_h + 26
    for ln in m["linhas_nome"]:
        y += 52 if ln is not m["linhas_nome"][0] else extra.cap * 44 + 6
        partes.append(f'<path d="{extra.caminho(ln, x0, y, 44)}" fill="{INK}"/>')
    y += 20
    for ln in m["linhas"]:
        y += 38
        partes.append(f'<path d="{medio.caminho(ln, x0, y, 26)}" fill="{TEXTO_CARTAO}"/>')
    # parte de baixo, presa ao fim do cartão
    by = 2 + ch - 40 - 50 - 6
    bt_tam, bt_h = 21, 50
    texto_bt = TEXTOS[lang]["ver"]
    bt_w = 22 + bold.largura(texto_bt, bt_tam) + 10 + 13 + 22
    partes.append(
        f'<rect x="{x0 + 5}" y="{by + 5}" width="{num(bt_w)}" height="{bt_h}" rx="{bt_h / 2}" fill="{INK}"/>'
        f'<rect x="{x0}" y="{by}" width="{num(bt_w)}" height="{bt_h}" rx="{bt_h / 2}" fill="#FFF" stroke="{INK}" stroke-width="2.5"/>'
        f'<path d="{bold.caminho(texto_bt, x0 + 22, by + bt_h / 2 + bold.cap * bt_tam / 2, bt_tam)}" fill="{INK}"/>'
        + seta(x0 + 22 + bold.largura(texto_bt, bt_tam) + 10, by + bt_h / 2 + 6.5, 13, INK)
    )
    tam_p, ph, gap = 20, 38, 10
    py = by - 26 - len(m["filas"]) * (ph + gap) + gap
    for fila in m["filas"]:
        x = x0
        for tec, w in fila:
            partes.append(
                f'<rect x="{num(x)}" y="{num(py)}" width="{num(w)}" height="{ph}" rx="{ph / 2}" fill="none" stroke="{INK}" stroke-width="2.2"/>'
                f'<path d="{semi.caminho(tec, x + w / 2, py + ph / 2 + semi.cap * tam_p / 2, tam_p, "middle")}" fill="{INK}"/>'
            )
            x += w + gap
        py += ph + gap
    defs = f'<clipPath id="c"><rect x="2" y="2" width="{cw}" height="{ch}" rx="40"/></clipPath>'
    # cada cartão torto do seu jeito; os da coluna da direita descem um pouco, para a grade não ficar perfeita
    mx, my, degrau = 12, 16, 30
    desce = degrau if PROJETOS.index(p) % 2 else 0
    corpo = (f'<g transform="translate({mx} {my + desce}) rotate({p["inclina"]} {W / 2} {H / 2})">'
             f'{"".join(partes)}</g>')
    salvar(f"projeto-{p['arquivo']}-{lang}.svg", svg(W + 2 * mx, H + 2 * my + degrau, nome, corpo, defs))


# ---------------------------------------------------------------- contato
def contato(lang):
    t = TEXTOS[lang]
    W, H, S = 1280, 430, 10
    w, h = W - S - 2, H - S - 2
    tam_t = 118
    _, ya, _, yb = pinyon.caixa(t["conversar"], w / 2, 0, tam_t, "middle")
    base_t = 52 - ya
    sub_y = base_t + yb + 58
    # a Rafa no canto, virada para o texto, com o balão
    s = .82
    wx, wy = w - 190, h - 92
    tam_b = 27
    bw = semi.largura(t["fala_contato"], tam_b) + 30
    bh = 56
    # o balão fica ao lado da cabeça, na altura do olho, longe da frase de cima
    bx, by = wx - 122 - bw, wy - 34 - bh / 2
    pm = by + bh / 2  # meio do balão, de onde sai a ponta
    fala = (
        f'<rect x="{num(bx + 4)}" y="{num(by + 4)}" width="{num(bw)}" height="{bh}" rx="16" fill="{INK}"/>'
        f'<rect x="{num(bx)}" y="{num(by)}" width="{num(bw)}" height="{bh}" rx="16" fill="{CREAM}" stroke="{INK}" stroke-width="2.2"/>'
        f'<path d="M{num(bx + bw - 1)} {num(pm - 9)}l15 13-15 3z" fill="{CREAM}" stroke="{INK}" stroke-width="2.2" stroke-linejoin="round"/>'
        f'<rect x="{num(bx + bw - 4)}" y="{num(pm - 8)}" width="4" height="10" fill="{CREAM}"/>'
        f'<path d="{semi.caminho(t["fala_contato"], bx + bw / 2, by + bh / 2 + semi.cap * tam_b / 2, tam_b, "middle")}" fill="{INK}"/>'
    )
    vida = anim_vida()
    flutua = repetir("", ["0 0", "0 -5", "0 0", "0 5", "0 0"], 2.6, "translate", SENO)
    rafa = (
        f'<g id="viva"><g transform="translate({num(wx)} {num(wy)}) scale({s})"><g>{flutua}{baleia("b", vida, espelhada=True)}</g></g></g>'
        f'<g id="parada"><g transform="translate({num(wx)} {num(wy)}) scale({s})">{baleia("b", espelhada=True)}</g></g>'
    )
    corpo = (
        f'<rect x="{S + 1}" y="{S + 1}" width="{w}" height="{h}" rx="30" fill="{VIO}"/>'
        f'<rect x="1" y="1" width="{w}" height="{h}" rx="30" fill="{PINK}" stroke="{INK}" stroke-width="2.4"/>'
        + estrela(E4, 120, 96, 64, HOT, f' stroke="{INK}" stroke-width="5" stroke-linejoin="round"')
        + estrela(E8, 150, h - 90, 56, VIO)
        + estrela(E4, w - 190, 80, 30, CREAM)
        + estrela(E4, w - 120, 150, 18, HOT)
        + f'<path d="{pinyon.caminho(t["conversar"], w / 2, base_t, tam_t, "middle")}" fill="{INK}"/>'
        + f'<path d="{medio.caminho(t["conversar_sub"], w / 2, sub_y, 36, "middle")}" fill="{INK}"/>'
        + fala + rafa
    )
    estilo = "#parada{display:none}@media (prefers-reduced-motion:reduce){#viva{display:none}#parada{display:inline}}"
    salvar(f"contato-{lang}.svg", svg(W, H, t["conversar"].replace("’", "'"), corpo, defs_baleia("b"), estilo))


def botao(nome, texto, fundo, com_seta=True):
    tam, h, pad, S = 16, 46, 22, 4
    lado = 12
    tw = bold.largura(texto, tam)
    w = pad + tw + (9 + lado if com_seta else 0) + pad
    base = 1 + h / 2 + bold.cap * tam / 2
    corpo = (
        f'<rect x="{S + 1}" y="{S + 1}" width="{num(w)}" height="{h}" rx="{h / 2}" fill="{INK}"/>'
        f'<rect x="1" y="1" width="{num(w)}" height="{h}" rx="{h / 2}" fill="{fundo}" stroke="{INK}" stroke-width="2"/>'
        f'<path d="{bold.caminho(texto, 1 + pad, base, tam)}" fill="{INK}"/>'
    )
    if com_seta:
        corpo += seta(1 + pad + tw + 9, 1 + h / 2 + lado / 2, lado, INK)
    salvar(nome, svg(math.ceil(w + S + 2), h + S + 2, texto, corpo))


# ---------------------------------------------------------------- cartelas de tecnologias
def pilula_adesivo(texto, cx, cy, ang, cor, tam=28, h=60, padx=24):
    """Pílula recortada como adesivo de notebook: borda branca, contorno ink, um pouco torta."""
    w = bold.largura(texto, tam) + 2 * padx
    b = 6  # borda branca do recorte
    return (
        f'<g transform="translate({num(cx)} {num(cy)}) rotate({num(ang)})">'
        f'<rect x="{num(-w / 2 - b + 3)}" y="{num(-h / 2 - b + 6)}" width="{num(w + 2 * b)}" height="{h + 2 * b}" '
        f'rx="{num(h / 2 + b)}" fill="#000" opacity=".3"/>'
        f'<rect x="{num(-w / 2 - b)}" y="{num(-h / 2 - b)}" width="{num(w + 2 * b)}" height="{h + 2 * b}" rx="{num(h / 2 + b)}" fill="#FFF"/>'
        f'<rect x="{num(-w / 2)}" y="{-h / 2}" width="{num(w)}" height="{h}" rx="{h / 2}" fill="{cor}" stroke="{INK}" stroke-width="2.6"/>'
        f'<path d="{bold.caminho(texto, 0, bold.cap * tam / 2, tam, "middle")}" fill="{INK}"/></g>'
    ), w


def cartela(lang, g):
    nome, techs = g["nome"][lang], g["techs"][lang]
    tam, ph, padx = 28, 60, 24
    giros = [-5, 3, -2, 6, -4, 2, 5, -3, 1, -6]
    # vão antes de cada pílula: negativo encosta na anterior, grande ganha uma estrelinha no meio
    vaos = [10, -6, 46, 14, -2, 42, 8, -4, 40, 12]
    larg = g["larg"]
    # linhas de tamanho parecido: quantas forem precisas, e cada uma vai até perto da média
    larguras = [bold.largura(tec, tam) + 2 * padx for tec in techs]
    soma = sum(larguras) + 14 * (len(techs) - 1)
    alvo = soma / math.ceil(soma / larg)
    filas, fila, x = [], [], 0.0
    for i, tec in enumerate(techs):
        w = larguras[i]
        vao = vaos[i % len(vaos)] if fila else 0
        if fila and (x + vao + w / 2 > alvo or x + vao + w > larg):
            filas.append((fila, x))
            fila, x, vao = [], 0.0, 0
        fila.append((tec, w, x + vao, vao, i))
        x += vao + w
    filas.append((fila, x))

    pad, topo = 50, 34  # topo: a etiqueta do grupo sai pela borda de cima
    passo = ph + 30
    pw = larg + 2 * pad
    ph_painel = len(filas) * passo - 30 + 2 * pad + 6
    desl, salto = [-16, 20, -6, 12], [0, 6, -4, 4]
    outras = [c for c in (CREAM, HOT, LIME, SKY, PINK) if c != g["cor"]]
    adesivos, estrelas, ne = "", "", 0
    for r, (fila, fw) in enumerate(filas):
        x0 = pad + (larg - fw) / 2 + desl[r % 4]
        cy = topo + pad + 3 + r * passo + ph / 2 + salto[r % 4]
        for tec, w, xp, vao, i in fila:
            d, _ = pilula_adesivo(tec, x0 + xp + w / 2, cy, giros[i % len(giros)], g["cor"], tam, ph, padx)
            adesivos += d
            if vao >= 36:
                estrelas += brilhinho(E4, x0 + xp - vao / 2, cy + (8 if ne % 2 else -10), 26, outras[ne % len(outras)], -ne * .7)
                ne += 1
    # uma estrela solta em cada canto vazio do painel
    estrelas += brilhinho(E4, pw - 30, topo + 28, 22, outras[ne % len(outras)], -1.1)
    estrelas += brilhinho(E4, 28, topo + ph_painel - 26, 18, outras[(ne + 1) % len(outras)], -2.3)

    et_d, _, ew, eh = rotulo_desenho(nome, CREAM, g["cor"], tam=27, asterisco=False)
    etiqueta = f'<g transform="translate(34 {num(topo - eh / 2)}) rotate(-4 {num(ew / 2)} {num(eh / 2)})">{et_d}</g>'
    corpo = (
        f'<rect x="12" y="{topo + 12}" width="{pw}" height="{ph_painel}" rx="38" fill="{VIO}"/>'
        f'<rect y="{topo}" width="{pw}" height="{ph_painel}" rx="38" fill="{NAVY}" stroke="{INK}" stroke-width="3"/>'
        f'<path d="M{num(pw * .58)} {topo}H{num(pw * .74)}L{num(pw * .52)} {topo + ph_painel}H{num(pw * .36)}Z" '
        f'fill="#FFF" opacity=".05" clip-path="url(#tampa)"/>'
        + estrelas + adesivos + etiqueta
    )
    defs = f'<clipPath id="tampa"><rect y="{topo}" width="{pw}" height="{ph_painel}" rx="38"/></clipPath>'
    caixa = (-2, 0, pw + 14, topo + ph_painel + 14)
    gr, w, h = girado(corpo, caixa, g["giro"])
    titulo = f"{nome}: {', '.join(techs)}"
    salvar(f"tecnologias-{g['chave']}-{lang}.svg", svg(w, h, titulo, gr, defs, PISCA))


# ---------------------------------------------------------------- a Rafa em outras poses
def rafa_no_ponto(x, y, ang, s, para_esquerda=False, anim=None):
    """A Rafa com a ponta da cauda em (x, y), voando no ângulo `ang` (graus, no sentido do voo)."""
    if para_esquerda:
        return (f'<g transform="translate({num(x)} {num(y)}) rotate({num(ang - 180)}) scale({s}) translate(-150 18)">'
                f'{baleia("b", anim, espelhada=True)}</g>')
    return (f'<g transform="translate({num(x)} {num(y)}) rotate({num(ang)}) scale({s}) translate(150 18)">'
            f'{baleia("b", anim)}</g>')


def cara_feliz(anim=None):
    """Olhos fechados de alegria e boca aberta, fixos."""
    a = dict(anim or {})
    for parte, valor in (("olho", 0), ("boca", 0), ("feliz", 1), ("riso", 1), ("boch", 1)):
        a[parte] = f'<set attributeName="opacity" to="{valor}"/>'
    return a


def balao_grande(texto, x, y, larg_max, tam, lado, alvo_y):
    """Balão de fala de várias linhas, com o canto de cima à esquerda em (x, y).

    A ponta sai pelo `lado` ("esq" ou "dir") na altura `alvo_y`. Devolve (desenho, largura, altura).
    """
    linhas = semi.quebrar_igual(texto, tam, larg_max)
    lh, px, py = tam * 1.3, tam * .8, tam * .62
    w = max(semi.largura(ln, tam) for ln in linhas) + 2 * px
    h = 2 * py + semi.cap * tam + (len(linhas) - 1) * lh + tam * .12
    yp = min(max(alvo_y, y + 22), y + h - 30)
    if lado == "dir":
        ponta = f'M{num(x + w - 2)} {num(yp - 13)}l26 10-26 10z'
        tapa = f'<rect x="{num(x + w - 6)}" y="{num(yp - 11)}" width="6" height="20" fill="{CREAM}"/>'
    else:
        ponta = f'M{num(x + 2)} {num(yp - 13)}l-26 10 26 10z'
        tapa = f'<rect x="{num(x)}" y="{num(yp - 11)}" width="6" height="20" fill="{CREAM}"/>'
    d = (f'<rect x="{num(x + 6)}" y="{num(y + 6)}" width="{num(w)}" height="{num(h)}" rx="24" fill="{INK}"/>'
         f'<path d="{ponta}" transform="translate(5 5)" fill="{INK}"/>'
         f'<rect x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}" rx="24" fill="{CREAM}" stroke="{INK}" stroke-width="2.6"/>'
         f'<path d="{ponta}" fill="{CREAM}" stroke="{INK}" stroke-width="2.6" stroke-linejoin="round"/>{tapa}')
    base = y + py + semi.cap * tam
    for ln in linhas:
        d += f'<path d="{semi.caminho(ln, x + w / 2, base, tam, "middle")}" fill="{INK}"/>'
        base += lh
    return d, w, h


VIVA_PARADA = "#parada{display:none}@media (prefers-reduced-motion:reduce){#viva{display:none}#parada{display:inline}}"


def divisor_rafa(lang, qual):
    """Divisor com o rastro colorido ondulando até a Rafa, que fala num balão."""
    W, H, s, wf = 1280, 300, .62, 5.6
    cores = [LIME, SKY, HOT, PINK, VIO]
    if qual == "trajetoria":
        ini = (-40, 246)
        segs = [((110, 282), (210, 249), (290, 222)), ((330, 210), (370, 198), (420, 190))]
        esquerda, texto, lado = False, TEXTOS[lang]["fala_trajetoria"], "esq"
    else:
        ini = (1330, 36)
        segs = [((1270, 26), (1200, 106), (1140, 118)), ((1110, 124), (1090, 128), (1062, 136))]
        esquerda, texto, lado = True, TEXTOS[lang]["fala_projetos"], "dir"
        cores = cores[::-1]  # voando para a esquerda, o lima continua em cima
    pts, total, _, em = amostrar_trajeto(ini, segs, 6.0)
    cabeca = total - 34
    (x0, y0), (x1, y1) = em(cabeca - 1), em(cabeca + 1)
    ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
    cx, cy = em(cabeca)
    centro = 4 * s if esquerda else -4 * s
    rastro = faixas_afinando(pts, cabeca, wf, cores, centro)
    # o balão fica na frente do bico
    frente_x = cx + math.cos(math.radians(ang)) * 300 * s
    tam = 40
    if esquerda:
        larg_max = frente_x - 70 - 2 * tam * .8
        bal, bw, bh = balao_grande(texto, 0, 0, larg_max, tam, lado, 0)
        bx, by = frente_x - 60 - bw, 34
        bal, bw, bh = balao_grande(texto, bx, by, larg_max, tam, lado, cy + 40)
    else:
        bx, by = frente_x + 40, 40
        bal, bw, bh = balao_grande(texto, bx, by, W - 40 - bx - 2 * tam * .8, tam, lado, cy - 26)
    vida = anim_vida()
    if not esquerda:
        vida = cara_feliz(vida)
    flutua = repetir("", ["0 0", "0 -5", "0 0", "0 5", "0 0"], 2.6, "translate", SENO)
    rafa = (
        f'<g id="viva"><g>{flutua}{rafa_no_ponto(cx, cy, ang, s, esquerda, vida)}</g></g>'
        f'<g id="parada">{rafa_no_ponto(cx, cy, ang, s, esquerda, None if esquerda else cara_feliz())}</g>'
    )
    if esquerda:
        estrelas = brilhinho(E4, 1210, 236, 30, HOT, -.6) + brilhinho(E8, 1130, 268, 20, LILAS, -1.8)
    else:
        estrelas = brilhinho(E4, 70, 70, 30, HOT, -.6) + brilhinho(E8, 170, 40, 22, LILAS, -1.8)
    corpo = estrelas + rastro + rafa + bal
    salvar(f"divisor-rafa-{qual}-{lang}.svg", svg(W, H, texto.replace("’", "'"), corpo, defs_baleia("b"), VIVA_PARADA + PISCA))


def divisor_onda(n, amp, lam, fase, estrelas):
    W, H, wf = 1280, 100, 6
    cores = [LIME, SKY, HOT, PINK, VIO]
    pts = [(x, H / 2 + amp * math.sin(2 * math.pi * x / lam + fase)) for x in range(-24, W + 25, 8)]
    defs = f'<path id="o" d="M{"L".join(f"{x} {num(y)}" for x, y in pts)}" fill="none"/>'
    faixas = "".join(f'<use href="#o" y="{num((i - 2) * wf)}" stroke="{c}" stroke-width="{num(wf + .6)}"/>'
                     for i, c in enumerate(cores))
    brilhos = "".join(brilhinho(d, x, y, w, c, -i * .9) for i, (d, x, y, w, c) in enumerate(estrelas))
    salvar(f"divisor-onda-{n}.svg", svg(W, H, "Onda com as cinco cores do rastro da Rafa", faixas + brilhos, defs, PISCA))


# ---------------------------------------------------------------- trajetória (formação e experiência)
def trajetoria(lang):
    t = TEXTOS[lang]
    itens = TRAJETORIA[lang]
    W = 1040
    px0, px1 = 14, W - 26              # o painel; a sombra ocupa os 12 restantes
    meio = (px0 + px1) / 2
    lw, padl, tam_t, tam_o, lh_t, lh_o = 380, 24, 33, 27, 41, 34
    sombras = [LIME, HOT, SKY, PINK, LIME, SKY]

    def etiqueta(tit, org, sombra):
        lt = extra.quebrar(tit, tam_t, lw - 2 * padl)
        lo = medio.quebrar(org, tam_o, lw - 2 * padl)
        w = max([extra.largura(ln, tam_t) for ln in lt] + [medio.largura(ln, tam_o) for ln in lo]) + 2 * padl
        y, d = padl + extra.cap * tam_t, ""
        for j, ln in enumerate(lt):
            y += lh_t if j else 0
            d += f'<path d="{extra.caminho(ln, padl, y, tam_t)}" fill="{INK}"/>'
        for j, ln in enumerate(lo):
            y += lh_o + (6 if j == 0 else 0)
            d += f'<path d="{medio.caminho(ln, padl, y, tam_o)}" fill="{TEXTO_CARTAO}"/>'
        h = y + padl + 4
        fundo = (f'<rect x="7" y="7" width="{num(w)}" height="{num(h)}" rx="22" fill="{sombra}"/>'
                 f'<rect width="{num(w)}" height="{num(h)}" rx="22" fill="{CREAM}" stroke="{INK}" stroke-width="2.4"/>')
        return fundo + d, w, h

    etiquetas = [etiqueta(tit, org, sombras[i]) for i, (tit, org) in enumerate(itens)]
    desce = 48                         # do trajeto até o topo da etiqueta
    topo = 48                          # borda de cima do painel; os adesivos de título ficam metade para fora
    y1 = topo + 112
    passo = math.ceil(desce + max(h for _, _, h in etiquetas) + 58)
    R = passo / 2
    k = .5523 * R
    xl, xr = px0 + 50 + R, px1 - 50 - R  # onde começam as curvas (com folga para a barbatana)
    folga = math.sqrt(R * R - (R - desce) ** 2)  # quanto a curva entra na altura do topo da etiqueta
    wmax = max(w for _, w, _ in etiquetas)
    dmin, dmax = wmax / 2 + 14, meio - (xl - folga) - wmax / 2 - 16  # o canto da etiqueta é arredondado
    assert dmin <= dmax, (dmin, dmax)
    D = (dmin + dmax) / 2
    xa, xb = meio - D, meio + D
    y2, y3 = y1 + passo, y1 + 2 * passo
    onda = 22

    def reta(p, q):
        return ((p[0] + (q[0] - p[0]) / 3, p[1]), (p[0] + 2 * (q[0] - p[0]) / 3, q[1]), q)

    ini = (-80, y1 + 14)
    segs = [
        ((40, y1 + 14), (xa - 120, y1), (xa, y1)),                                           # 0 entra até a parada 1
        ((xa + 90, y1), (meio - 90, y1 - onda), (meio, y1 - onda)),
        ((meio + 90, y1 - onda), (xb - 90, y1), (xb, y1)),                                   # 2 parada 2
        reta((xb, y1), (xr, y1)),
        ((xr + k, y1), (xr + R, y1 + R - k), (xr + R, y1 + R)),                              # 4 meio da curva
        ((xr + R, y1 + R + k), (xr + k, y2), (xr, y2)),
        reta((xr, y2), (xb, y2)),                                                            # 6 parada 3
        ((xb - 90, y2), (meio + 90, y2 - onda), (meio, y2 - onda)),
        ((meio - 90, y2 - onda), (xa + 90, y2), (xa, y2)),                                   # 8 parada 4
        reta((xa, y2), (xl, y2)),
        ((xl - k, y2), (xl - R, y2 + R - k), (xl - R, y2 + R)),                              # 10 meio da curva
        ((xl - R, y2 + R + k), (xl - k, y3), (xl, y3)),
        reta((xl, y3), (xa, y3)),                                                            # 12 parada 5
        ((xa + 90, y3), (meio - 90, y3 - onda), (meio, y3 - onda)),
        ((meio + 90, y3 - onda), (xb - 90, y3), (xb, y3)),                                   # 14 parada 6
        ((xb + 120, y3), (W - 60, y3 - 12), (W + 90, y3 - 12)),                              # 15 sai
    ]
    caminho, _ = trajeto(ini, segs)
    pts, total, marcas, em = amostrar_trajeto(ini, segs, 9.0)
    pinos =[marcas[j] for j in (0, 2, 6, 8, 12, 14)]
    pinos_xy = [(xa, y1), (xb, y1), (xb, y2), (xa, y2), (xa, y3), (xb, y3)]
    ys_linha = [y1, y1, y2, y2, y3, y3]
    viradas = [marcas[4], marcas[10]]
    H = math.ceil(y3 + desce + max(h for _, _, h in etiquetas[4:]) + 44 + 12)

    # ---- quando a Rafa está onde: chega em cada parada, espera e segue
    s, alem, T = .5, 36, 16.0
    marcos, tt = [(0.0, 0.0)], 0.0
    for p, dur in zip(pinos, (1.3, 1.1, 1.7, 1.1, 1.7, 1.1)):
        tt += dur
        marcos.append((tt, p + alem))
        tt += .9
        marcos.append((tt, p + alem))
    tt += 1.0
    marcos.append((tt, total))
    fim_voo = tt

    def dist(x):
        for (ta, da), (tb, db) in zip(marcos, marcos[1:]):
            if x <= tb:
                u = (x - ta) / (tb - ta)
                return da + (db - da) * u * u * (3 - 2 * u)
        return total

    n = 400
    tempos = [T * j / n for j in range(n + 1)]
    ds = [dist(x) for x in tempos]
    kt = ";".join(f"{j / n:.4f}".rstrip("0").rstrip(".") or "0" for j in range(n + 1))
    kp = ";".join(f"{d / total:.5f}" for d in ds)
    rep = f'dur="{T}s" repeatCount="indefinite"'
    mov = f'<animateMotion path="{caminho}" keyPoints="{kp}" keyTimes="{kt}" calcMode="linear" {rep}'

    # ---- o rastro: cinco faixas paralelas ao trajeto (deslocadas na normal), que terminam no bico
    wf, BA, BS = 3.6, 24, 6
    junta = BA + BS / 2
    cores = [LIME, SKY, HOT, PINK, VIO]
    defs_faixas, faixas = "", []
    for i, c in enumerate(cores):
        off = (i - 2) * wf
        xy = [(x + nx * off, y + ny * off) for x, y, nx, ny, _ in pts]
        L = [0.0]
        for a, b in zip(xy, xy[1:]):
            L.append(L[-1] + math.dist(a, b))
        defs_faixas += (f'<polyline id="f{i}" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in xy)}" '
                        f'fill="none" stroke-linejoin="round"/>')
        faixas.append((c, L))

    def comp(L, d):
        if d <= 0:
            return 0.0
        f = min(d / total, 1) * (len(L) - 1)
        j = min(int(f), len(L) - 2)
        return L[j] + (L[j + 1] - L[j]) * (f - j)

    def faixa(i, d_cauda=None):
        c, L = faixas[i]
        attrs = f'href="#f{i}" stroke="{c}" stroke-width="{num(wf + .5)}" stroke-dasharray="{num(L[-1])} 99999"'
        if d_cauda is not None:
            return f'<use {attrs} stroke-dashoffset="{num(L[-1] - comp(L, d_cauda - junta))}"/>'
        vals = ";".join(num(L[-1] - comp(L, d - junta)) for d in ds)
        return f'<use {attrs} stroke-dashoffset="{num(L[-1])}"><animate attributeName="stroke-dashoffset" values="{vals}" {rep}/></use>'

    def corda(d):
        (ax, ay), (bx_, by_) = em(d), em(d - junta)
        return math.degrees(math.atan2(ay - by_, ax - bx_))

    angs = [corda(d) for d in ds]
    for j in range(1, len(angs)):  # sem saltos de 360
        while angs[j] - angs[j - 1] > 180:
            angs[j] -= 360
        while angs[j] - angs[j - 1] < -180:
            angs[j] += 360

    def bico_forma():
        frente = 8
        xs = [frente - q * 2 for q in range((frente + BA) // 2 + 1)] + [-(BA + BS)]
        out = ""
        for i, c in enumerate(cores):
            a, b = (i - 2.5) * wf - .25, (i - 1.5) * wf + .25
            cima, baixo = [], []
            for x in xs:
                u = min(max((frente - x) / (frente + BA), 0), 1)
                f = .3 + .7 * u * u * (3 - 2 * u)
                cima.append(f"{num(x)} {num(a * f)}")
                baixo.append(f"{num(x)} {num(b * f)}")
            out += f'<path d="M{"L".join(cima)}L{"L".join(reversed(baixo))}Z" fill="{c}"/>'
        return out

    bico = f'<g id="bico">{bico_forma()}</g>'
    gira = ";".join(f"{a:.2f}" for a in angs)
    bico_vivo = (f'<g>{mov}/><g><animateTransform attributeName="transform" type="rotate" values="{gira}" '
                 f'keyTimes="{kt}" {rep}/><use href="#bico"/></g></g>')
    some = (  # o rastro some depois que ela sai, e o laço recomeça limpof'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;{(fim_voo + .3) / T:.4f};'
            f'{(fim_voo + 1.0) / T:.4f};1" {rep}/>')
    rastro_vivo = f'<g>{some}{"".join(faixa(i) for i in range(5))}{bico_vivo}</g>'

    # ---- a Rafa: uma cópia voando para a direita e outra (espelhada, de pé) para a esquerda
    def momento(d_alvo):
        for x, d in zip(tempos, ds):
            if d >= d_alvo:
                return x
        return T

    tv1, tv2 = momento(viradas[0]), momento(viradas[1])
    vida = anim_vida()
    troca = lambda a, b: (f'<animate attributeName="opacity" values="{a};{b};{a}" keyTimes="0;{tv1 / T:.4f};'
                          f'{tv2 / T:.4f}" calcMode="discrete" {rep}/>')
    rafa_viva = (
        f'<g>{mov} rotate="auto"/>'
        f'<g>{troca(1, 0)}<g transform="scale({s}) translate(150 18)">{baleia("b", vida)}</g></g>'
        f'<g opacity="0">{troca(0, 1)}<g transform="scale({s}) translate(150 -18) rotate(180)">'
        f'{baleia("b", vida, espelhada=True)}</g></g></g>'
    )
    # parada: ela espera na última parada, com o rastro inteiro atrás
    d_fim = pinos[-1] + alem
    (ax, ay), (bx_, by_) = em(d_fim - .5), em(d_fim + .5)
    fx, fy = em(d_fim)
    rastro_parado = (
        "".join(faixa(i, d_fim) for i in range(5))
        + f'<g transform="translate({num(fx)} {num(fy)}) rotate({num(corda(d_fim))})"><use href="#bico"/></g>'
    )
    rafa_parada = (f'<g transform="translate({num(fx)} {num(fy)}) rotate({num(math.degrees(math.atan2(by_ - ay, bx_ - ax)))})">'
                   f'<g transform="scale({s}) translate(150 18)">{baleia("b")}</g></g>')

    # ---- painel, caminho pontilhado, paradas e etiquetas
    hp = H - 12 - topo
    painel = (f'<rect x="{px0 + 12}" y="{topo + 12}" width="{px1 - px0}" height="{hp}" rx="40" fill="{VIO}"/>'
              f'<rect x="{px0}" y="{topo}" width="{px1 - px0}" height="{hp}" rx="40" fill="#120E2A" stroke="{INK}" stroke-width="3"/>')
    pontilhado = (f'<path d="{caminho}" fill="none" stroke="{CREAM}" stroke-width="5" stroke-linecap="round" '
                  f'stroke-dasharray="0 15" opacity=".5"/>')
    pinos_d = "".join(estrela_colada(x, y, 34, sombras[i]) for i, (x, y) in enumerate(pinos_xy))
    giros = [-1.5, 1.2, -1, 1.8, -1.6, 1]
    etq = ""
    for i, ((d, w, h), (x, _)) in enumerate(zip(etiquetas, pinos_xy)):
        ex, ey = x - w / 2, ys_linha[i] + desce
        etq += f'<g transform="translate({num(ex)} {num(ey)}) rotate({giros[i]} {num(w / 2)} {num(h / 2)})">{d}</g>'
    brilhos = (brilhinho(E4, px0 + 40, y1 + 150, 24, PINK, -.4) + brilhinho(E8, px1 - 34, y2 + 150, 22, LILAS, -1.4)
               + brilhinho(E4, meio, H - 40, 18, LIME, -2.2) + brilhinho(E4, px1 - 60, topo + 40, 16, CREAM, -.9))
    # adesivos de título, metade para fora da borda de cima
    adesivos = ""
    for chave, fundo, sombra, enf, giro, x in (("formacao", LIME, HOT, ("estrela", PINK, "se"), -2.5, xa - 70),
                                                ("experiencia", SKY, VIO, ("asterisco", HOT, "id"), 3.5, xb - 40)):
        d, caixa, w, h = rotulo_desenho(t[chave], fundo, sombra, enf)
        adesivos += (f'<g transform="translate({num(x - w / 2)} {num(topo - h / 2)}) rotate({giro} {num(w / 2)} {num(h / 2)})">'
                     f'{d}</g>')

    defs = (f'<clipPath id="dentro"><rect x="{px0}" y="{topo}" width="{px1 - px0}" height="{hp}" rx="40"/></clipPath>'
            + defs_faixas + bico + defs_baleia("b"))
    corpo = (
        painel
        + f'<g clip-path="url(#dentro)">{brilhos}{pontilhado}'
          f'<g class="viva">{rastro_vivo}</g><g class="parada">{rastro_parado}</g>'
          f'{pinos_d}{etq}<g class="viva">{rafa_viva}</g><g class="parada">{rafa_parada}</g></g>'
        + adesivos
    )
    estilo = (".parada{display:none}@media (prefers-reduced-motion:reduce){.viva{display:none}.parada{display:inline}}"
              + PISCA)
    salvar(f"trajetoria-{lang}.svg", svg(W, H, t["titulo_trajetoria"], corpo, defs, estilo))


# ---------------------------------------------------------------- tudo
if __name__ == "__main__":
    for lang in ("pt", "en"):
        t = TEXTOS[lang]
        banner(lang)
        for chave, texto in t["pilulas"]:
            pilula_topo(lang, chave, texto)
        rotulo_sobre(lang)
        rotulo(lang, "tecnologias", PINK, VIO, 2.5, ("estrela", LIME, "id"))
        for g in GRUPOS:
            cartela(lang, g)
        trajetoria(lang)  # os adesivos de Formação e Experiência ficam dentro dela
        divisor_rafa(lang, "trajetoria")
        divisor_rafa(lang, "projetos")
        fitas(lang)
        contato(lang)
        botao(f"botao-email-{lang}.svg", t["email"], HOT, com_seta=False)
        botao(f"botao-portfolio-{lang}.svg", t["portfolio"], LIME)
    # todos os cartões com a mesma altura, nos dois idiomas
    medidas = [medir_cartao(lang, p) for lang in ("pt", "en") for p in PROJETOS]
    altura = math.ceil(max(m["topo"] + 30 + m["baixo"] for m in medidas)) + 16
    for lang in ("pt", "en"):
        for p in PROJETOS:
            cartao(lang, p, altura)
    idioma("us", "English", False)
    idioma("us", "English", True)
    idioma("br", "Português", False)
    idioma("br", "Português", True)
    botao("botao-linkedin.svg", "LinkedIn", WHITE)
    baleia_sozinha()
    divisor()
    divisor_onda(1, 14, 720, 0.0, [(E4, 140, 18, 22, PINK), (E8, 760, 84, 20, LIME), (E4, 1150, 16, 18, SKY)])
    divisor_onda(2, 18, 900, math.pi, [(E8, 330, 16, 22, HOT), (E4, 980, 86, 20, SKY), (E4, 60, 84, 16, LIME)])
