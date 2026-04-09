"""Script de depuración para prueba3.pc — solo genera cuádruplos sin ejecutar."""
import sys
sys.path.insert(0, '.')

from lexer import Lexer
from parser import Parser
from codegen import CodeGen

src = open('pruebas/prueba3.pc', encoding='utf-8').read()
tokens = Lexer(src).tokenize()
ast    = Parser(tokens).parse()
quads  = CodeGen(ast).generate()

print(f'Total cuadruplos: {len(quads)}')
print()
for i, (op, o1, o2, r) in enumerate(quads, 0):
    marker = ' <-- LABEL' if op == 'LABEL' else ''
    marker2 = ' <-- JMPT (do-while)' if op == 'JMPT' else ''
    marker3 = ' <-- JMP' if op == 'JMP' else ''
    print(f'  [{i:>2}] {op:<8} {o1:<16} {o2:<12} {r}{marker}{marker2}{marker3}')
