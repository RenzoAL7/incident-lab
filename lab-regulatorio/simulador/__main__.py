import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from comun import Espacio
from simulador import airflow
from simulador.datos import generar
from simulador.escenarios import ESCENARIOS, simular

VARIANTES = ("practica", "solucion")
VERDE, ROJO, GRIS, FIN = ("\033[32m", "\033[31m", "\033[2m", "\033[0m") if sys.stdout.isatty() else [""] * 4


def verificar(args) -> int:
    nombres = [args.escenario] if args.escenario else list(ESCENARIOS)
    print(f"Simulando en '{args.variante}': {', '.join(nombres)}...", flush=True)
    inicio, superados = time.monotonic(), 0
    with ThreadPoolExecutor(len(nombres)) as grupo:  # cada escenario tiene su propio espacio
        for nombre, p in zip(nombres, grupo.map(lambda n: simular(args.variante, n), nombres)):
            ok = all(r[0] for r in p.resultados)
            superados += ok
            print(f"\n{VERDE + '✔' if ok else ROJO + '✘'} {nombre}{FIN}  {ESCENARIOS[nombre].__doc__}")
            for bien, que, detalle in p.resultados:
                print(f"    {VERDE + '✔' if bien else ROJO + '✘'}{FIN} {que}" + ("" if bien else f"\n      {GRIS}{detalle}{FIN}"))
    print(f"\n{superados} de {len(nombres)} escenarios superados en {time.monotonic() - inicio:.0f} s")
    return 0 if superados == len(nombres) else 1


def datos(args) -> int:
    for i in range(args.dias):
        fecha = str(args.fecha + timedelta(days=i))
        for v in VARIANTES:
            generar(Espacio(v), fecha, filas=args.filas)
    print(f"{args.dias} día(s) desde {args.fecha} en datos/<variante>/lab/entrada")
    return 0


def correr(args) -> int:
    corrida = airflow.lanzar(args.variante, str(args.fecha), "lab")
    print(f"http://localhost:8080/dags/{args.variante}/runs/{corrida}", flush=True)
    final = airflow.esperar(args.variante, corrida)
    print(final)
    return 0 if final == "success" else 1


p = argparse.ArgumentParser(prog="./lab")
sub = p.add_subparsers(required=True)
c = sub.add_parser("verificar")
c.add_argument("variante", choices=VARIANTES, nargs="?", default="practica")
c.add_argument("escenario", choices=ESCENARIOS, nargs="?")
c.set_defaults(f=verificar)
c = sub.add_parser("datos")
c.add_argument("fecha", type=date.fromisoformat)
c.add_argument("--dias", type=int, default=1)
c.add_argument("--filas", type=int, default=600)
c.set_defaults(f=datos)
c = sub.add_parser("correr")
c.add_argument("variante", choices=VARIANTES)
c.add_argument("fecha", type=date.fromisoformat)
c.set_defaults(f=correr)
args = p.parse_args()
sys.exit(args.f(args))
