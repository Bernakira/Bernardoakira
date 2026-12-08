# -*- coding: utf-8 -*-
"""Gera o logotipo FICTÍCIO 'Gestora Alfa' usado no cabeçalho do e-mail (positivo e negativo)."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
for nome, cor in (("logo_positivo", "#1C2430"), ("logo_negativo", "#FFFFFF")):
    fig = plt.figure(figsize=(2.36, 0.84), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 236); ax.set_ylim(0, 84); ax.axis("off")
    ax.add_patch(FancyBboxPatch((6, 20), 44, 44, boxstyle="round,pad=0,rounding_size=10", fc="#5FA89A", ec="none"))
    ax.text(28, 42, "α", ha="center", va="center", fontsize=26, color="#FFFFFF", fontweight="bold")
    ax.text(62, 50, "GESTORA", fontsize=11, color=cor, fontweight="bold", va="center")
    ax.text(62, 30, "ALFA", fontsize=19, color=cor, fontweight="bold", va="center")
    fig.savefig(os.path.join(AQUI, nome + ".png"), transparent=True)
    plt.close(fig)
