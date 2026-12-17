"""Gera os SVGs do README do perfil a partir de perfil.json e de dados públicos do GitHub.

Uso: ``python scripts/gerar_perfil.py``. Usa só a biblioteca padrão. O token (``GITHUB_TOKEN``) é
opcional e serve para o calendário de contribuições; sem ele o calendário é omitido.
Nada é executável dentro dos SVGs: só formas, texto e animações CSS.
"""
from __future__ import annotations

import json
import os
import subprocess
import urllib.request
from typing import Any
from urllib.parse import quote
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from xml.sax.saxutils import escape

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "profile"

# Paleta do site rafael_io: fundo escuro e azul de destaque.
BG, PAINEL, PAINEL2, LINHA = "#10141c", "#181f2b", "#141d2c", "#2c3748"
TEXTO, MUDO, ACENTO, ACENTO2, SUAVE, CLARO = "#edf2fa", "#a2aec0", "#80baff", "#539aee", "#91b2dc", "#c5dfff"
NIVEIS = ["#1b283c", "#203c60", "#34609a", "#539aee", "#80baff"]
SERIE = [ACENTO, ACENTO2, "#4a78b5", "#34609a", SUAVE, MUDO]  # cores da barra de linguagens
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
SANS = "-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
LARG_MONO = 0.6    # largura média de um caractere monoespaçado, em em
LARG_SANS = 0.53   # largura média aproximada da fonte sem serifa, em em

ESTILO_BASE = f"""
.m{{font-family:{MONO}}} .s{{font-family:{SANS}}}
@keyframes blink{{0%,49%{{opacity:1}}50%,100%{{opacity:0}}}}
@keyframes surge{{from{{opacity:0}}}}
@keyframes digita{{from{{width:0}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
"""


def esc(texto: str) -> str:
    """Escape de texto para XML."""
    return escape(str(texto), {'"': "&quot;"})


def quebrar(texto: str, largura_px: float, tamanho: float, fator: float) -> list[str]:
    """Quebre o texto em linhas que caibam na largura, estimando o tamanho dos caracteres."""
    maximo = max(8, int(largura_px / (tamanho * fator)))
    linhas, atual = [], ""
    for palavra in texto.split():
        if atual and len(atual) + 1 + len(palavra) > maximo:
            linhas.append(atual)
            atual = palavra
        else:
            atual = f"{atual} {palavra}".strip()
    if atual:
        linhas.append(atual)
    return linhas


def svg(largura: int, altura: int, titulo: str, corpo: str, descricao: str = "") -> str:
    """Monte o documento SVG com título e descrição acessíveis."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" height="{altura}" '
            f'viewBox="0 0 {largura} {altura}" role="img" aria-labelledby="t d">'
            f'<title id="t">{esc(titulo)}</title><desc id="d">{esc(descricao or titulo)}</desc>'
            f"<style>{ESTILO_BASE}</style>{corpo}</svg>")


def cursor(x: float, y: float, altura: float, atraso: float = 0.0) -> str:
    """Cursor de bloco que pisca."""
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="9" height="{altura:.1f}" fill="{ACENTO}" '
            f'style="animation:blink 1.1s steps(1) {atraso}s infinite"/>')


def moldura(larg: int, a: int, raio: int = 12, preenchimento: str = BG) -> str:
    """Retângulo de fundo com borda fina."""
    return (f'<rect x="0.5" y="0.5" width="{larg - 1}" height="{a - 1}" rx="{raio}" '
            f'fill="{preenchimento}" stroke="{LINHA}"/>')


# ----------------------------------------------------------------------------- cabeçalho
def gerar_header(cfg: dict) -> str:
    """Cabeçalho animado: nome, frase digitada com cursor e janela de código."""
    larg, a = 1000, 300
    frase = cfg["frase"]
    n = len(frase)
    cw = 17 * LARG_MONO
    x0, y0 = 44, 232
    corpo = [moldura(larg, a)]
    corpo.append(f'<text x="28" y="38" class="m" font-size="13" fill="{MUDO}">~/{esc(cfg["usuario"])} · '
                 f'online · {esc(cfg["local"])}</text>')
    corpo.append(f'<circle cx="{larg - 36}" cy="34" r="4" fill="{ACENTO}"/>')
    corpo.append(f'<text x="44" y="118" class="s" font-size="58" font-weight="600" fill="{TEXTO}">'
                 f'{esc(cfg["nome"].split()[0])}</text>')
    corpo.append(f'<text x="44" y="178" class="s" font-size="58" font-weight="600" fill="{ACENTO}">'
                 f'{esc(" ".join(cfg["nome"].split()[1:]))}</text>')
    corpo.append(f'<text x="44" y="208" class="m" font-size="14" fill="{SUAVE}">'
                 f'{esc(cfg["cargo"])} · {esc(" · ".join(cfg["stack_header"][:4]))}</text>')
    # linha de comando com digitação passo a passo
    dur = max(1.2, n * 0.09)
    corpo.append(f'<text x="{x0}" y="{y0 + 5}" class="m" font-size="17" fill="{ACENTO2}">&gt;</text>')
    corpo.append(f'<clipPath id="tp"><rect x="{x0 + 22}" y="{y0 - 14}" width="{n * cw:.1f}" height="26" '
                 f'style="animation:digita {dur:.2f}s steps({n}) .6s both"/></clipPath>')
    corpo.append(f'<text x="{x0 + 22}" y="{y0 + 5}" class="m" font-size="17" fill="{TEXTO}" clip-path="url(#tp)">'
                 f'{esc(frase)}</text>')
    # O cursor termina no fim do texto; a animação o traz da esquerda (sem animação, fica no fim).
    corpo.append(f'<g style="animation:desloca {dur:.2f}s steps({n}) .6s both">'
                 f'{cursor(x0 + 22 + n * cw, y0 - 13, 22)}</g>')
    corpo.append(f'<style>@keyframes desloca{{from{{transform:translateX(-{n * cw:.1f}px)}}}}</style>')
    # janela de código
    jx, jy, jl, ja = 560, 62, 400, 200
    corpo.append(f'<rect x="{jx}" y="{jy}" width="{jl}" height="{ja}" rx="10" fill="{PAINEL}" stroke="{LINHA}"/>')
    for i, cor in enumerate([LINHA, LINHA, ACENTO2]):
        corpo.append(f'<circle cx="{jx + 20 + i * 16}" cy="{jy + 18}" r="4.5" fill="{cor}"/>')
    corpo.append(f'<text x="{jx + jl - 16}" y="{jy + 22}" text-anchor="end" class="m" font-size="12" fill="{MUDO}">'
                 f'rafael.ts</text>')
    corpo.append(f'<line x1="{jx}" x2="{jx + jl}" y1="{jy + 34}" y2="{jy + 34}" stroke="{LINHA}"/>')
    stack = ", ".join(f'"{s}"' for s in cfg["stack_header"][:4])
    codigo = [
        [("const ", ACENTO), ("rafael", TEXTO), (" = {", MUDO)],
        [("  local", SUAVE), (": ", MUDO), (f'"{cfg["local"]}"', CLARO), (",", MUDO)],
        [("  cargo", SUAVE), (": ", MUDO), (f'"{cfg["cargo"]}"', CLARO), (",", MUDO)],
        [("  foco", SUAVE), (": ", MUDO), ('"dados em tempo real"', CLARO), (",", MUDO)],
        [("  stack", SUAVE), (": [", MUDO), (stack, CLARO), ("],", MUDO)],
        [("};", MUDO)],
    ]
    for i, partes in enumerate(codigo):
        y = jy + 62 + i * 25
        tspans = "".join(f'<tspan fill="{cor}">{esc(t)}</tspan>' for t, cor in partes)
        corpo.append(f'<text x="{jx + 20}" y="{y}" class="m" font-size="13" xml:space="preserve" '
                     f'style="animation:surge .4s ease {0.4 + i * 0.3:.1f}s both">{tspans}</text>')
    return svg(larg, a, f'{cfg["nome"]}, {cfg["cargo"]}', "".join(corpo),
               f'Cabeçalho do perfil de {cfg["nome"]}: {cfg["cargo"]}. Frase animada: {frase}.')


# ----------------------------------------------------------------------------- títulos de seção
def gerar_titulo(numero: str, comando: str, rotulo: str, usuario: str) -> str:
    """Título de seção no formato de prompt de terminal, com cursor piscando."""
    larg, a = 880, 44
    prefixo = f"{numero}  "
    texto_prompt = f"{usuario}@github:~$ "
    tam = 15
    cw = tam * LARG_MONO
    x_cmd = 22 + (len(prefixo) + len(texto_prompt)) * cw
    corpo = [moldura(larg, a, 8, PAINEL2), f'<rect x="0" y="6" width="3" height="{a - 12}" rx="1.5" fill="{ACENTO}"/>',
             (f'<text x="22" y="28" class="m" font-size="{tam}" xml:space="preserve">'
             f'<tspan fill="{MUDO}">{esc(prefixo)}</tspan><tspan fill="{ACENTO2}">{esc(texto_prompt)}</tspan>'
             f'<tspan fill="{TEXTO}" font-weight="600">{esc(comando)}</tspan></text>'),
             cursor(x_cmd + len(comando) * cw + 4, 13, 19),
             f'<text x="{larg - 18}" y="27" text-anchor="end" class="m" font-size="12" fill="{MUDO}">{esc(rotulo)}</text>']
    return svg(larg, a, f"{numero} {rotulo}", "".join(corpo))


# ----------------------------------------------------------------------------- cartões
def gerar_sobre(cfg: dict) -> str:
    """Cartão de apresentação com parágrafo e linhas rótulo/valor."""
    larg = 880
    par = quebrar(cfg["sobre"], larg - 64, 15, LARG_SANS)
    y = 44
    corpo = [f'<rect x="0" y="0" width="{larg}" height="0"/>']
    for linha in par:
        corpo.append(f'<text x="32" y="{y}" class="s" font-size="15" fill="{TEXTO}">{esc(linha)}</text>')
        y += 24
    y += 6
    corpo.append(f'<line x1="32" x2="96" y1="{y}" y2="{y}" stroke="{ACENTO}" stroke-width="2"/>')
    y += 30
    for rotulo, valor in cfg["linhas"]:
        corpo.append(f'<text x="32" y="{y}" class="m" font-size="13" fill="{ACENTO}">◆</text>')
        corpo.append(f'<text x="52" y="{y}" class="m" font-size="13" fill="{SUAVE}">{esc(rotulo)}</text>')
        for i, parte in enumerate(quebrar(valor, larg - 64 - 170, 14, LARG_SANS)):
            corpo.append(f'<text x="190" y="{y + i * 20}" class="s" font-size="14" fill="{TEXTO}">{esc(parte)}</text>')
            if i:
                y += 20
        y += 30
    a = y + 6
    corpo[0] = moldura(larg, a)
    return svg(larg, a, "Sobre", "".join(corpo), cfg["sobre"])


def gerar_marcos(cfg: dict) -> str:
    """Três números de destaque da trajetória."""
    larg, a, n = 880, 132, len(cfg["marcos"])
    gap = 16
    w = (larg - gap * (n - 1)) / n
    corpo = []
    for i, (numero, rotulo, detalhe) in enumerate(cfg["marcos"]):
        x = i * (w + gap)
        corpo.append(f'<g style="animation:surge .5s ease {i * 0.15:.2f}s both">'
                     f'<rect x="{x + .5:.1f}" y="0.5" width="{w - 1:.1f}" height="{a - 1}" rx="10" fill="{PAINEL}" stroke="{LINHA}"/>'
                     f'<rect x="{x + 1:.1f}" y="1" width="{w - 2:.1f}" height="3" fill="{ACENTO}"/>'
                     f'<text x="{x + 22:.1f}" y="62" class="s" font-size="40" font-weight="600" fill="{ACENTO}" '
                     f'style="font-variant-numeric:tabular-nums">{esc(numero)}</text>'
                     f'<text x="{x + 22:.1f}" y="88" class="s" font-size="14" font-weight="600" fill="{TEXTO}">{esc(rotulo)}</text>'
                     f'<text x="{x + 22:.1f}" y="110" class="m" font-size="12" fill="{MUDO}">{esc(detalhe)}</text></g>')
    return svg(larg, a, "Marcos da trajetória", "".join(corpo),
               "; ".join(f"{n} {r} ({d})" for n, r, d in cfg["marcos"]))


def chip(x: float, y: float, texto: str, tam: int = 11) -> tuple[str, float]:
    """Pílula de tag; devolve o SVG e a largura usada."""
    w = len(texto) * tam * LARG_MONO + 16
    return (f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="20" rx="10" fill="{PAINEL2}" stroke="{LINHA}"/>'
            f'<text x="{x + w / 2:.1f}" y="{y + 14}" text-anchor="middle" class="m" font-size="{tam}" fill="{SUAVE}">'
            f'{esc(texto)}</text>'), w


def gerar_projeto(item: dict, dados: dict | None, em_construcao: bool = False) -> str:
    """Cartão de projeto, público (com dados do GitHub) ou em construção (sem link)."""
    larg, a = 430, 208
    corpo = [moldura(larg, a, 10, PAINEL), f'<rect x="1" y="1" width="{larg - 2}" height="3" fill="{ACENTO if not em_construcao else ACENTO2}"/>',
             f'<text x="20" y="30" class="m" font-size="12" fill="{MUDO}">{esc(item.get("kicker", ""))}</text>']
    etiqueta = "em construção" if em_construcao else "público"
    ew = len(etiqueta) * 11 * LARG_MONO + 18
    corpo.append(f'<rect x="{larg - ew - 16:.1f}" y="16" width="{ew:.1f}" height="20" rx="10" fill="none" '
                 f'stroke="{ACENTO if not em_construcao else SUAVE}"/>'
                 f'<text x="{larg - 16 - ew / 2:.1f}" y="30" text-anchor="middle" class="m" font-size="11" '
                 f'fill="{ACENTO if not em_construcao else SUAVE}">{etiqueta}</text>')
    corpo.append(f'<text x="20" y="62" class="s" font-size="20" font-weight="600" fill="{TEXTO}">{esc(item["titulo"])}</text>')
    for i, parte in enumerate(quebrar(item["descricao"], larg - 40, 13, LARG_SANS)[:4]):
        corpo.append(f'<text x="20" y="{86 + i * 18}" class="s" font-size="13" fill="{MUDO}">{esc(parte)}</text>')
    x = 20.0
    for tag in item.get("tags", [])[:5]:
        s, w = chip(x, 156, tag)
        if x + w > larg - 20:
            break
        corpo.append(s)
        x += w + 6
    if dados and not em_construcao:
        info = f'{dados.get("language") or "—"} · atualizado {dados["pushed_at"][:10]}'
        corpo.append(f'<text x="20" y="196" class="m" font-size="11" fill="{MUDO}">{esc(info)}</text>')
    return svg(larg, a, item["titulo"], "".join(corpo), item["descricao"])


# ----------------------------------------------------------------------------- estatísticas
def gerar_stats(perfil: dict, repos: list[dict], linguagens: Counter, calendario: dict | None,
                contagem: tuple[int, int] | None = None) -> str:
    """Números do GitHub, barra de linguagens e calendário de contribuições."""
    larg = 880
    corpo, y = [], 0
    estrelas = sum(r["stargazers_count"] for r in repos)
    anos = max(1, datetime.now(UTC).year - int(perfil["created_at"][:4]))
    # Só números agregados: nenhum nome de repositório privado é lido ou exibido.
    if contagem:
        primeiro = (str(contagem[0]), "repositórios", f"incluindo {contagem[1]} privados")
    else:
        primeiro = (str(perfil["public_repos"]), "repositórios públicos", "somente dados públicos")
    cartoes = [primeiro,
               (str(len(repos)), "projetos próprios", "sem forks"),
               (str(estrelas), "estrelas recebidas", "nos repositórios públicos"),
               (str(anos), "anos no GitHub", f'desde {perfil["created_at"][:4]}')]
    gap = 16
    w = (larg - gap * 3) / 4
    for i, (num, rot, det) in enumerate(cartoes):
        x = i * (w + gap)
        corpo.append(f'<rect x="{x + .5:.1f}" y="0.5" width="{w - 1:.1f}" height="104" rx="10" fill="{PAINEL}" stroke="{LINHA}"/>'
                     f'<text x="{x + 20:.1f}" y="50" class="s" font-size="34" font-weight="600" fill="{ACENTO}" '
                     f'style="font-variant-numeric:tabular-nums">{esc(num)}</text>'
                     f'<text x="{x + 20:.1f}" y="74" class="s" font-size="13" font-weight="600" fill="{TEXTO}">{esc(rot)}</text>'
                     f'<text x="{x + 20:.1f}" y="92" class="m" font-size="11" fill="{MUDO}">{esc(det)}</text>')
    y = 104 + 20
    total = sum(linguagens.values()) or 1
    top = linguagens.most_common(6)
    corpo.append(f'<rect x="0.5" y="{y + .5}" width="{larg - 1}" height="150" rx="10" fill="{PAINEL}" stroke="{LINHA}"/>')
    corpo.append(f'<text x="20" y="{y + 30}" class="s" font-size="14" font-weight="600" fill="{TEXTO}">Linguagens mais usadas</text>')
    corpo.append(f'<text x="{larg - 20}" y="{y + 30}" text-anchor="end" class="m" font-size="11" fill="{MUDO}">por bytes nos repositórios públicos</text>')
    xb, larg_barra = 20.0, larg - 40
    corpo.append(f'<clipPath id="barra"><rect x="20" y="{y + 44}" width="{larg_barra}" height="12" rx="6"/></clipPath><g clip-path="url(#barra)">')
    for i, (nome, bytes_) in enumerate(top):
        wseg = larg_barra * bytes_ / total
        corpo.append(f'<rect x="{xb:.1f}" y="{y + 44}" width="{wseg + .5:.1f}" height="12" fill="{SERIE[i % len(SERIE)]}"/>')
        xb += wseg
    corpo.append("</g>")
    for i, (nome, bytes_) in enumerate(top):
        cx = 20 + (i % 3) * ((larg - 40) / 3)
        cy = y + 86 + (i // 3) * 26
        corpo.append(f'<circle cx="{cx + 5:.1f}" cy="{cy - 4}" r="5" fill="{SERIE[i % len(SERIE)]}"/>'
                     f'<text x="{cx + 18:.1f}" y="{cy}" class="s" font-size="13" fill="{TEXTO}">{esc(nome)}</text>'
                     f'<text x="{cx + ((larg - 40) / 3) - 24:.1f}" y="{cy}" text-anchor="end" class="m" font-size="12" '
                     f'fill="{MUDO}" style="font-variant-numeric:tabular-nums">{100 * bytes_ / total:.1f}%</text>')
    y += 150 + 20
    if calendario:
        semanas = calendario["weeks"]
        alt = 178
        corpo.append(f'<rect x="0.5" y="{y + .5}" width="{larg - 1}" height="{alt}" rx="10" fill="{PAINEL}" stroke="{LINHA}"/>')
        corpo.append(f'<text x="20" y="{y + 30}" class="s" font-size="14" font-weight="600" fill="{TEXTO}">Contribuições no último ano</text>')
        corpo.append(f'<text x="20" y="{y + alt - 12}" class="m" font-size="11" fill="{MUDO}">conforme o calendário do perfil no GitHub</text>')
        corpo.append(f'<text x="{larg - 20}" y="{y + 30}" text-anchor="end" class="m" font-size="12" fill="{ACENTO}" '
                     f'style="font-variant-numeric:tabular-nums">{calendario["total"]} contribuições</text>')
        celula, passo = 11, 14
        x0 = (larg - len(semanas) * passo) / 2
        maximo = max((d["contributionCount"] for s in semanas for d in s["contributionDays"]), default=0) or 1
        for ix, sem in enumerate(semanas):
            for d in sem["contributionDays"]:
                c = d["contributionCount"]
                nivel = 0 if c == 0 else min(4, 1 + int(3 * c / maximo))
                corpo.append(f'<rect x="{x0 + ix * passo:.1f}" y="{y + 50 + d["weekday"] * passo}" width="{celula}" '
                             f'height="{celula}" rx="2" fill="{NIVEIS[nivel]}"><title>{esc(d["date"])}: {c}</title></rect>')
        y += alt + 8
    else:
        y += 0
    return svg(larg, y, "Atividade no GitHub", "".join(corpo),
               f"{perfil['public_repos']} repositórios públicos, {estrelas} estrelas, {len(repos)} projetos próprios.")


def escurecer(cor: str, fator: float) -> str:
    """Escureça uma cor hexadecimal multiplicando os canais por ``fator``."""
    r, g, b = (int(cor[i:i + 2], 16) for i in (1, 3, 5))
    return f"#{int(r * fator):02x}{int(g * fator):02x}{int(b * fator):02x}"


def gerar_contribuicoes_3d(calendario: dict) -> str:
    """Calendário de contribuições como barras isométricas (3D), uma por dia, em SVG puro."""
    a, folga, h_max = 13.0, 0.12, 92.0
    semanas = calendario["weeks"]
    maximo = max((d["contributionCount"] for s in semanas for d in s["contributionDays"]), default=0) or 1
    larg, topo = 880, 72.0
    x0 = larg / 2 - (len(semanas) - 1 - 6) * a / 2  # centraliza a diagonal da grade

    def ponto(i: float, j: float, z: float) -> tuple[float, float]:
        """Projeta semana ``i``, dia ``j`` e altura ``z`` no plano da tela."""
        return x0 + (i - j) * a, topo + (i + j) * a / 2 - z

    celulas = []
    for i, sem in enumerate(semanas):
        for d in sem["contributionDays"]:
            celulas.append((i + d["weekday"], i, d["weekday"], d))
    celulas.sort(key=lambda c: (c[0], c[1]))  # de trás para a frente (pintor)
    corpo = []
    for _, i, j, d in celulas:
        n = d["contributionCount"]
        nivel = 0 if n == 0 else min(4, 1 + int(3 * n / maximo))
        z = 2.0 if n == 0 else 5 + h_max * n / maximo
        topo_cor = NIVEIS[nivel]
        u0, u1 = i + folga, i + 1 - folga
        v0, v1 = j + folga, j + 1 - folga
        p = {nome: ponto(u, v, zz) for nome, (u, v, zz) in {
            "t00": (u0, v0, z), "t10": (u1, v0, z), "t11": (u1, v1, z), "t01": (u0, v1, z),
            "b01": (u0, v1, 0), "b11": (u1, v1, 0), "b10": (u1, v0, 0)}.items()}
        def poly(chaves: list[str], cor: str) -> str:
            return f'<polygon points="{" ".join(f"{p[k][0]:.1f},{p[k][1]:.1f}" for k in chaves)}" fill="{cor}"/>'
        atraso = i * 0.02
        corpo.append(
            f'<g style="animation:surge .6s ease-out both;animation-delay:{atraso:.2f}s">'
            + poly(["t01", "t11", "b11", "b01"], escurecer(topo_cor, 0.62))
            + poly(["t11", "t10", "b10", "b11"], escurecer(topo_cor, 0.42))
            + poly(["t00", "t10", "t11", "t01"], topo_cor)
            + "</g>")
    altura = int(topo + (len(semanas) + 7) * a / 2 + 44)
    cabecalho = (moldura(larg, altura, 12, PAINEL)
                 + f'<text x="24" y="32" class="s" font-size="15" font-weight="600" fill="{TEXTO}">Contribuições em 3D</text>'
                 + f'<text x="{larg - 24}" y="32" text-anchor="end" class="m" font-size="12" fill="{ACENTO}" '
                 f'style="font-variant-numeric:tabular-nums">{calendario["total"]} no último ano</text>'
                 + f'<text x="24" y="{altura - 20}" class="m" font-size="11" fill="{MUDO}">'
                 f"altura proporcional ao número de contribuições por dia (máximo: {maximo})</text>")
    return svg(larg, altura, "Contribuições em 3D", cabecalho + "".join(corpo),
               f"Barras isométricas com as contribuições diárias do último ano, total de {calendario['total']}.")


def gerar_stack(cfg: dict) -> str:
    """Grupos de tecnologias em pílulas, com quebra de linha automática."""
    larg, y = 880, 36
    corpo = []
    for rotulo, itens in cfg["stack"]:
        corpo.append(f'<text x="24" y="{y}" class="m" font-size="12" fill="{ACENTO}">◆ {esc(rotulo)}</text>')
        y += 14
        x = 24.0
        for item in itens:
            s, w = chip(x, y, item, 12)
            w = len(item) * 12 * LARG_MONO + 16
            if x + w > larg - 24:
                x, y = 24.0, y + 28
                s, w = chip(x, y, item, 12)
            corpo.append(s)
            x += w + 8
        y += 44
    a = y - 8
    corpo.insert(0, moldura(larg, a))
    return svg(larg, a, "Tecnologias", "".join(corpo),
               "; ".join(f"{r}: {', '.join(i)}" for r, i in cfg["stack"]))


# ----------------------------------------------------------------------------- README
def gerar_readme(cfg: dict) -> str:
    """Monte o README do perfil que reúne os SVGs e os links."""
    u, nome, lk = cfg["usuario"], cfg["nome"], cfg["links"]
    emb = cfg["em_construcao"]

    def tit(arq: str, alt: str) -> str:
        """Título de seção como imagem SVG."""
        return f'## <img src="profile/{arq}.svg" width="880" alt="{alt}" />'

    def badge(rotulo: str, cor: str, logo: str, url: str) -> str:
        """Selo de link no estilo do tema."""
        return (
            f'<a href="{esc(url)}"><img src="https://img.shields.io/badge/{quote(rotulo)}-181f2b?style=flat-square&logo={quote(logo)}'
            f'&logoColor={cor}&labelColor=181f2b&color=181f2b" alt="{esc(rotulo)}" /></a>')

    cards = "\n  ".join(
        f'<a href="https://github.com/{esc(u)}/{esc(i["repo"])}"><img src="profile/project-{n}.svg" width="49%" alt="{esc(i["titulo"])}: {esc(i["descricao"])}" /></a>'
        for n, i in enumerate(cfg["destaques"], 1))
    linhas = [
        f'<div align="center">\n\n<img src="profile/header.svg" width="100%" alt="{esc(nome)}, {esc(cfg["cargo"])}" />\n\n<br/>\n',
        (f'{badge("LinkedIn", "80baff", "linkedin", lk["linkedin"])}\n{badge("Kaggle", "80baff", "kaggle", lk["kaggle"])}\n'
        f'{badge("Site pessoal", "80baff", "githubpages", lk["site"])}\n\n</div>\n'),
        tit("title-about", "01 / Sobre"),
        f'<p align="center">\n  <img src="profile/about-card.svg" width="880" alt="{esc(cfg["sobre"])}" />\n</p>\n',
        tit("title-marcos", "02 / Trajetória"),
        '<p align="center">\n  <img src="profile/marcos.svg" width="880" alt="Marcos da trajetória profissional" />\n</p>\n',
        tit("title-projetos", "03 / Projetos em destaque"),
        f'<p align="center">\n  {cards}\n</p>\n',
    ]
    if emb:
        privados = "\n  ".join(f'<img src="profile/building-{n}.svg" width="49%" alt="{esc(i["titulo"])}: {esc(i["descricao"])}" />'
                               for n, i in enumerate(emb, 1))
        linhas += [tit("title-construcao", "04 / Em construção"), f'<p align="center">\n  {privados}\n</p>\n',
                   '<p align="center"><sub>Repositórios privados enquanto estão em desenvolvimento.</sub></p>\n']
    linhas += [
        tit("title-stack", "05 / Tecnologias"),
        '<p align="center">\n  <img src="profile/stack.svg" width="880" alt="Tecnologias que uso" />\n</p>\n',
        f'<p align="center">\n  <img src="https://skillicons.dev/icons?i={esc(quote(cfg["icones"], safe=","))}&theme=dark&perline=16" alt="Ícones das tecnologias" />\n</p>\n',
        tit("title-stats", "06 / Atividade"),
        '<p align="center">\n  <img src="profile/stats.svg" width="880" alt="Estatísticas do GitHub" />\n</p>\n',
        '<p align="center">\n  <img src="profile/contributions-3d.svg" width="880" alt="Contribuições do último ano em barras 3D" />\n</p>\n',
        tit("title-contato", "07 / Contato"),
        ('<p align="center">Aberto a conversas sobre dados, streaming e engenharia.<br/>\n'
        f'<a href="{esc(lk["linkedin"])}">LinkedIn</a> · <a href="{esc(lk["kaggle"])}">Kaggle</a> · <a href="{esc(lk["site"])}">Site pessoal</a></p>\n'),
        ('<p align="center"><sub>Os cartões e as estatísticas são gerados por <code>scripts/gerar_perfil.py</code> '
        'em um GitHub Action diário, mostrando dos repositórios privados apenas a contagem.</sub></p>\n'),
    ]
    return "\n".join(linhas)


# ----------------------------------------------------------------------------- GitHub API
def token() -> str | None:
    """Token do ambiente; localmente, o do ``gh`` se estiver instalado."""
    for nome in ("PERFIL_TOKEN", "GITHUB_TOKEN"):
        if os.getenv(nome):
            return os.environ[nome]
    try:
        return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=10, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def api(caminho: str, tk: str | None, corpo: dict | None = None) -> Any:
    """Chame a API do GitHub (REST ou GraphQL) e devolva o JSON."""
    url = "https://api.github.com/" + caminho.lstrip("/")
    req = urllib.request.Request(url, data=json.dumps(corpo).encode() if corpo else None,
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "perfil-readme"})
    if tk:
        req.add_header("Authorization", f"Bearer {tk}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def listar_repos(usuario: str, tk: str | None) -> list[dict]:
    """Liste todos os repositórios públicos do usuário, paginando a API."""
    todos: list[dict] = []
    pagina = 1
    while True:
        lote = api(f"users/{usuario}/repos?per_page=100&type=owner&page={pagina}", tk)
        todos += lote
        if len(lote) < 100:
            return todos
        pagina += 1


def calendario(usuario: str, tk: str | None) -> dict | None:
    """Calendário de contribuições dos últimos 12 meses (precisa de token)."""
    if not tk:
        return None
    consulta = ("query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{totalContributions "
                "weeks{contributionDays{contributionCount date weekday}}}}}}")
    try:
        dados = api("graphql", tk, {"query": consulta, "variables": {"u": usuario}})
        cal = dados["data"]["user"]["contributionsCollection"]["contributionCalendar"]
        return {"total": cal["totalContributions"], "weeks": cal["weeks"]}
    except (OSError, KeyError, TypeError, ValueError):
        return None


def contagem_repos(usuario: str, tk: str | None) -> tuple[int, int] | None:
    """Total de repositórios próprios e quantos são privados (apenas contagens, exige token com ``repo``)."""
    if not tk:
        return None
    consulta = ("query($u:String!){user(login:$u){all:repositories(ownerAffiliations:OWNER){totalCount} "
                "priv:repositories(ownerAffiliations:OWNER,privacy:PRIVATE){totalCount}}}")
    try:
        d = api("graphql", tk, {"query": consulta, "variables": {"u": usuario}})["data"]["user"]
        return d["all"]["totalCount"], d["priv"]["totalCount"]
    except (OSError, KeyError, TypeError, ValueError):
        return None


def main() -> None:
    """Leia a configuração, consulte o GitHub e escreva os SVGs em ``profile/``."""
    cfg = json.loads((RAIZ / "perfil.json").read_text(encoding="utf-8"))
    SAIDA.mkdir(exist_ok=True)

    def escrever(nome: str, conteudo: str) -> None:
        """Grave um arquivo gerado em ``profile/``."""
        (SAIDA / nome).write_text(conteudo, encoding="utf-8")

    u = cfg["usuario"]
    escrever("header.svg", gerar_header(cfg))
    secoes = [("title-about", "01", "whoami", "sobre"), ("title-marcos", "02", "cat marcos.log", "trajetória"),
              ("title-projetos", "03", "ls projetos/ --destaque", "projetos"),
              ("title-stack", "05", "cat stack.json", "tecnologias"), ("title-stats", "06", "git log --stat --all", "atividade"),
              ("title-contato", "07", "./contato.sh", "contato")]
    if cfg["em_construcao"]:
        secoes.insert(3, ("title-construcao", "04", "git checkout em-construcao", "em construção"))
    # Remove arquivos de execuções anteriores que deixaram de ser gerados.
    for velho in SAIDA.glob("building-*.svg"):
        velho.unlink()
    if not cfg["em_construcao"]:
        (SAIDA / "title-construcao.svg").unlink(missing_ok=True)
    for arq, n, cmd, rot in secoes:
        escrever(f"{arq}.svg", gerar_titulo(n, cmd, rot, u))
    escrever("about-card.svg", gerar_sobre(cfg))
    escrever("marcos.svg", gerar_marcos(cfg))
    escrever("stack.svg", gerar_stack(cfg))
    (RAIZ / "README.md").write_text(gerar_readme(cfg), encoding="utf-8")
    tk = token()
    try:
        perfil = api(f"users/{u}", tk)
        repos = [r for r in listar_repos(u, tk) if not r["fork"] and r["name"] != u]
    except OSError as erro:
        print(f"Sem acesso à API ({erro}); mantendo os SVGs de dados anteriores.")
        perfil = None
    por_nome = {r["name"]: r for r in repos} if perfil else {}
    for i, item in enumerate(cfg["destaques"], 1):
        escrever(f"project-{i}.svg", gerar_projeto(item, por_nome.get(item["repo"])))
    for i, item in enumerate(cfg["em_construcao"], 1):
        escrever(f"building-{i}.svg", gerar_projeto(item, None, True))
    if perfil:
        linguagens: Counter = Counter()
        ignorar = set(cfg.get("linguagens_ignorar", []))
        for r in repos:
            try:
                linguagens.update({k: v for k, v in api(f'repos/{u}/{r["name"]}/languages', tk).items() if k not in ignorar})
            except OSError:
                continue
        cal = calendario(u, tk)
        escrever("stats.svg", gerar_stats(perfil, repos, linguagens, cal, contagem_repos(u, tk)))
        if cal:
            escrever("contributions-3d.svg", gerar_contribuicoes_3d(cal))
    print("SVGs gerados em", SAIDA)


if __name__ == "__main__":
    main()
