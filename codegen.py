"""
codegen.py — Generador de código intermedio para PseudoC.

Recorre el AST producido por el Parser y genera una lista de cuádruplos.
Cada cuádruplo es una tupla de 4 strings: (operador, op1, op2, resultado).

Convenciones:
  - Variables temporales: t1, t2, t3, ...
  - Etiquetas:            L1, L2, L3, ...
  - Operando ausente representado como '-'

No importa ni depende de interpreter.py.
"""


class CodeGenError(Exception):
    pass


class CodeGen:
    """
    Generador de código intermedio (cuádruplos) para PseudoC.

    Uso:
        cg   = CodeGen(ast)
        quads = cg.generate()   # lista de tuplas (op, op1, op2, res)
    """

    def __init__(self, ast: dict):
        self.ast    = ast
        self.quads: list[tuple[str, str, str, str]] = []
        self._temp_count  = 0
        self._label_count = 0

    # ── contadores ────────────────────────────────────────────────────────

    def _new_temp(self) -> str:
        self._temp_count += 1
        return f"t{self._temp_count}"

    def _new_label(self) -> str:
        self._label_count += 1
        return f"L{self._label_count}"

    # ── emisión ───────────────────────────────────────────────────────────

    def _emit(self, op: str, op1: str, op2: str, res: str):
        self.quads.append((op, op1, op2, res))

    # ── punto de entrada ─────────────────────────────────────────────────

    def generate(self) -> list[tuple[str, str, str, str]]:
        """Genera y devuelve la lista completa de cuádruplos."""
        self._gen_programa(self.ast)
        return self.quads

    # ── programa ─────────────────────────────────────────────────────────

    def _gen_programa(self, node: dict):
        # Las declaraciones no generan cuádruplos (solo las sentencias)
        for stmt in node.get('stmts', []):
            self._gen_sentencia(stmt)

    # ── sentencias ────────────────────────────────────────────────────────

    def _gen_sentencia(self, node: dict):
        if node is None:
            return
        kind = node['node']
        if kind == 'asignacion':
            self._gen_asignacion(node)
        elif kind == 'if_sent':
            self._gen_if(node)
        elif kind == 'for_sent':
            self._gen_for(node)
        elif kind == 'while_sent':
            self._gen_while(node)
        elif kind == 'do_while':
            self._gen_do_while(node)
        elif kind == 'printf_sent':
            self._gen_printf(node)
        elif kind == 'return_sent':
            self._gen_return(node)
        elif kind == 'bloque':
            for s in node.get('stmts', []):
                self._gen_sentencia(s)
        elif kind == 'empty_stmt':
            pass
        else:
            raise CodeGenError(f"Nodo desconocido: {kind}")

    # ── asignación ───────────────────────────────────────────────────────

    def _gen_asignacion(self, node: dict):
        """
        asignacion → ID = expr ;
        Si hay índice de arreglo: ID[idx] = expr
        """
        res_val = self._gen_expr(node['expr'])
        target  = node['id']

        if node.get('index') is not None:
            idx_val = self._gen_expr(node['index'])
            # Representamos el destino con arreglo como ID[idx]
            target = f"{node['id']}[{idx_val}]"

        self._emit('=', res_val, '-', target)

    # ── if / if-else ──────────────────────────────────────────────────────

    def _gen_if(self, node: dict):
        cond_t = self._gen_condicion(node['cond'])

        if node.get('else') is None:
            # Solo if
            l_end = self._new_label()
            self._emit('JMPF', cond_t, '-', l_end)
            self._gen_sentencia(node['then'])
            self._emit('LABEL', l_end, '-', '-')
        else:
            # if-else
            l_else = self._new_label()
            l_end  = self._new_label()
            self._emit('JMPF', cond_t, '-', l_else)
            self._gen_sentencia(node['then'])
            self._emit('JMP', '-', '-', l_end)
            self._emit('LABEL', l_else, '-', '-')
            self._gen_sentencia(node['else'])
            self._emit('LABEL', l_end, '-', '-')

    # ── for ───────────────────────────────────────────────────────────────

    def _gen_for(self, node: dict):
        # Inicialización
        self._gen_asignacion(node['init'])
        # Etiqueta de inicio del ciclo
        l_start = self._new_label()
        l_end   = self._new_label()
        self._emit('LABEL', l_start, '-', '-')
        # Condición
        cond_t = self._gen_condicion(node['cond'])
        self._emit('JMPF', cond_t, '-', l_end)
        # Cuerpo
        self._gen_sentencia(node['body'])
        # Actualización
        self._gen_asignacion(node['update'])
        self._emit('JMP', '-', '-', l_start)
        self._emit('LABEL', l_end, '-', '-')

    # ── while ─────────────────────────────────────────────────────────────

    def _gen_while(self, node: dict):
        l_start = self._new_label()
        l_end   = self._new_label()
        self._emit('LABEL', l_start, '-', '-')
        cond_t = self._gen_condicion(node['cond'])
        self._emit('JMPF', cond_t, '-', l_end)
        self._gen_sentencia(node['body'])
        self._emit('JMP', '-', '-', l_start)
        self._emit('LABEL', l_end, '-', '-')

    # ── do-while ──────────────────────────────────────────────────────────

    def _gen_do_while(self, node: dict):
        l_start = self._new_label()
        self._emit('LABEL', l_start, '-', '-')
        self._gen_sentencia(node['body'])
        cond_t = self._gen_condicion(node['cond'])
        self._emit('JMPT', cond_t, '-', l_start)

    # ── printf ────────────────────────────────────────────────────────────

    def _gen_printf(self, node: dict):
        self._emit('PRINT', f'"{node["value"]}"', '-', '-')

    # ── return ────────────────────────────────────────────────────────────

    def _gen_return(self, node: dict):
        val = self._gen_expr(node['expr'])
        self._emit('RETURN', val, '-', '-')

    # ── condición ────────────────────────────────────────────────────────

    def _gen_condicion(self, node: dict) -> str:
        """
        condicion → expr RELOP expr (LOGOP condicion)?
        Devuelve el nombre del temporal que contiene el resultado booleano.
        """
        left_t  = self._gen_expr(node['left'])
        right_t = self._gen_expr(node['right'])
        res_t   = self._new_temp()
        self._emit(node['op'], left_t, right_t, res_t)

        if node.get('next') is not None:
            logop = node['next']['logop']
            rest_t = self._gen_condicion(node['next']['cond'])
            combined = self._new_temp()
            op_str = 'AND' if logop == '&&' else 'OR'
            self._emit(op_str, res_t, rest_t, combined)
            return combined

        return res_t

    # ── expresión ────────────────────────────────────────────────────────

    def _gen_expr(self, node: dict) -> str:
        """
        Genera cuádruplos para una expresión y devuelve el operando
        que contiene su valor (variable, temporal o constante).
        """
        kind = node['node']

        if kind == 'binop':
            left_t  = self._gen_expr(node['left'])
            right_t = self._gen_expr(node['right'])
            res_t   = self._new_temp()
            self._emit(node['op'], left_t, right_t, res_t)
            return res_t

        if kind == 'neg':
            inner = self._gen_expr(node['expr'])
            res_t = self._new_temp()
            self._emit('NEG', inner, '-', res_t)
            return res_t

        if kind == 'id':
            if node.get('index') is not None:
                idx_t = self._gen_expr(node['index'])
                res_t = self._new_temp()
                self._emit('LOAD', f"{node['name']}[{idx_t}]", '-', res_t)
                return res_t
            return node['name']

        if kind == 'const':
            return node['value']

        raise CodeGenError(f"Nodo de expresión desconocido: {kind}")
