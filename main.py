"""
main.py — Interfaz principal del compilador PseudoC.

Uso:
    python main.py ruta/al/archivo.pc

Fases:
    1. Análisis léxico  (lexer.py)
    2. Análisis sintáctico (parser.py)
    3. Generación de código intermedio (codegen.py)
    4. Menú interactivo para examinar resultados y ejecutar

Solo usa módulos de la biblioteca estándar más los módulos del proyecto.
"""

import sys
import os

from lexer        import Lexer, LexerError
from lexer        import (get_identifiers, get_const_int, get_const_real,
                          get_const_hex, get_strings, get_arop, get_logop,
                          get_keywords, get_delimiters)
from parser       import Parser, ParserError
from codegen      import CodeGen, CodeGenError
from interpreter  import Interpreter, InterpreterError


# ──────────────────────────────────────────────
# Menú
# ──────────────────────────────────────────────

MENU = """
╔══════════════════════════════════════════╗
║   COMPILADOR PSEUDO-C — MENÚ PRINCIPAL   ║
╠══════════════════════════════════════════╣
║  1. Lista de Identificadores             ║
║  2. Lista de Constantes Enteras          ║
║  3. Lista de Constantes Reales           ║
║  4. Lista de Cadenas                     ║
║  5. Lista de Operadores Aritméticos      ║
║  6. Lista de Operadores Lógicos          ║
║  7. Lista de Palabras Reservadas         ║
║  8. Lista de Delimitadores               ║
║  9. Lista completa de tokens             ║
║ 10. Mostrar Código Intermedio            ║
║ 11. Ejecutar el programa                 ║
║ 12. Salir                                ║
╚══════════════════════════════════════════╝"""


def print_menu():
    print(MENU)


def handle_option(opt: int, tokens, quads):
    """Ejecuta la acción correspondiente a la opción del menú."""

    if opt == 1:
        items = get_identifiers(tokens)
        print("Identificadores:", ', '.join(items) if items else '(ninguno)')

    elif opt == 2:
        items = get_const_int(tokens)
        print("Constantes enteras:", ', '.join(items) if items else '(ninguno)')

    elif opt == 3:
        items = get_const_real(tokens)
        print("Constantes reales:", ', '.join(items) if items else '(ninguno)')

    elif opt == 4:
        items = get_strings(tokens)
        print("Cadenas:", ', '.join(f'"{s}"' for s in items) if items else '(ninguno)')

    elif opt == 5:
        items = get_arop(tokens)
        print("Operadores aritméticos:", ', '.join(items) if items else '(ninguno)')

    elif opt == 6:
        items = get_logop(tokens)
        print("Operadores lógicos:", ', '.join(items) if items else '(ninguno)')

    elif opt == 7:
        items = get_keywords(tokens)
        print("Palabras reservadas:", ', '.join(items) if items else '(ninguno)')

    elif opt == 8:
        items = get_delimiters(tokens)
        print("Delimitadores:", ', '.join(items) if items else '(ninguno)')

    elif opt == 9:
        print("Lista completa de tokens:")
        for tok in tokens:
            print(f"  ({tok.type}, {tok.lexeme!r})")

    elif opt == 10:
        print("Código Intermedio (cuádruplos):")
        for i, (op, op1, op2, res) in enumerate(quads, start=1):
            print(f"  ({i:>3})  {op:<8}  {op1:<12}  {op2:<12}  {res}")

    elif opt == 11:
        print("── Ejecutando el programa ──────────────────────────")
        try:
            interp = Interpreter(quads)
            interp.run()
        except InterpreterError as e:
            print(e)
        print("── Fin de ejecución ────────────────────────────────")

    else:
        print("Opción no válida. Ingrese un número del 1 al 12.")


# ──────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────

def main():
    # Verificar argumento
    if len(sys.argv) < 2:
        print("Uso: python main.py <archivo>")
        sys.exit(1)

    filepath = sys.argv[1]

    # Verificar que el archivo existe
    if not os.path.isfile(filepath):
        print(f"Error: no se encontró el archivo '{filepath}'")
        sys.exit(1)

    # Leer el archivo fuente
    with open(filepath, 'r', encoding='utf-8') as f:
        source = f.read()

    print(f"\n  Compilando: {filepath}\n")

    # ── Fase 1: Análisis léxico ──────────────────────────────────────
    try:
        lexer  = Lexer(source)
        tokens = lexer.tokenize()
        print(f"  [OK] Análisis léxico — {len(tokens)} tokens generados.")
    except LexerError as e:
        print(e)
        sys.exit(1)

    # ── Fase 2: Análisis sintáctico ──────────────────────────────────
    try:
        parser = Parser(tokens)
        ast    = parser.parse()
        print("  [OK] Análisis sintáctico — AST construido.")
    except ParserError as e:
        print(e)
        sys.exit(1)

    # ── Fase 3: Generación de código intermedio ───────────────────────
    try:
        cg    = CodeGen(ast)
        quads = cg.generate()
        print(f"  [OK] Código intermedio — {len(quads)} cuádruplos generados.\n")
    except CodeGenError as e:
        print(e)
        sys.exit(1)

    # ── Menú interactivo ─────────────────────────────────────────────
    while True:
        print_menu()
        try:
            raw = input("  Seleccione una opción: ").strip()
            opt = int(raw)
        except (ValueError, EOFError):
            print("  Por favor ingrese un número del 1 al 12.")
            continue

        if opt == 12:
            print("  Hasta luego.\n")
            break

        handle_option(opt, tokens, quads)
        print()   # línea en blanco de separación


if __name__ == '__main__':
    main()
