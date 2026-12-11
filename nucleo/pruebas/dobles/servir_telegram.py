#!/usr/bin/python3
"""Levanta el doble de Telegram en un puerto fijo y anota lo que recibe. Uso: servir_telegram.py <puerto> <archivo de registro>"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import telegram, http.server

puerto, registro = int(sys.argv[1]), sys.argv[2]
d = telegram.Doble.__new__(telegram.Doble)
telegram.Doble.__init__(d)
print(d.url, flush=True)
vistos = 0
while True:
    time.sleep(1)
    if len(d.enviados) > vistos:
        with open(registro, "a") as f:
            for t in d.enviados[vistos:]:
                f.write(t.replace("\n", " | ") + "\n")
        vistos = len(d.enviados)
