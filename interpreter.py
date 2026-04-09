"""
interpreter.py — Intérprete de cuádruplos para PseudoC.

Recorre la lista de cuádruplos generada por CodeGen y los ejecuta
manteniendo una tabla de variables y un program counter (pc).

No importa ni depende de ningún otro módulo del compilador.
"""


class InterpreterError(Exception):
    pass


class Interpreter:
    """
    Ejecutor de cuádruplos de PseudoC.

    Uso:
        interp = Interpreter(quads)
        interp.run()
    """

    # Límite de instrucciones para evitar bucles infinitos accidentales
    MAX_STEPS = 2_000_000

    def __init__(self, quads: list[tuple[str, str, str, str]]):
        self.quads      = quads
        self.tabla_vars : dict[str, object] = {}
        self.tabla_labels: dict[str, int]   = {}
        self.pc         = 0

    # ── inicialización ────────────────────────────────────────────────────

    def _build_label_table(self):
        """Recorre los cuádruplos para construir tabla_labels."""
        for idx, (op, op1, op2, res) in enumerate(self.quads):
            if op == 'LABEL':
                self.tabla_labels[op1] = idx

    # ── resolución de operandos ───────────────────────────────────────────

    def _resolve(self, operand: str) -> object:
        """
        Convierte un operando string a su valor numérico o booleano.
        Prioridad: tabla_vars → literal numérico → cadena literal.
        """
        if operand == '-':
            return None

        # Variable o temporal en tabla_vars
        if operand in self.tabla_vars:
            return self.tabla_vars[operand]

        # Acceso a arreglo: ID[idx]
        if '[' in operand and operand.endswith(']'):
            base, rest = operand.split('[', 1)
            idx_str  = rest[:-1]
            idx_val  = self._resolve(idx_str)
            arr_key  = f"{base}[{int(idx_val)}]"
            return self.tabla_vars.get(arr_key, 0)

        # Cadena literal (con comillas)
        if operand.startswith('"') and operand.endswith('"'):
            return operand[1:-1]

        # Constante hexadecimal
        if operand.startswith('0x') or operand.startswith('0X'):
            return int(operand, 16)

        # Número real
        if '.' in operand or 'E' in operand or 'e' in operand:
            try:
                return float(operand)
            except ValueError:
                pass

        # Número entero
        try:
            return int(operand)
        except ValueError:
            pass

        # Devuelve 0 si la variable no fue inicializada (comportamiento permisivo)
        return 0

    def _store(self, dest: str, value: object):
        """Guarda value en tabla_vars, soportando destinos de arreglo."""
        if '[' in dest and dest.endswith(']'):
            # arreglo: ID[idx]
            base, rest = dest.split('[', 1)
            idx_str = rest[:-1]
            idx_val = self._resolve(idx_str)
            arr_key = f"{base}[{int(idx_val)}]"
            self.tabla_vars[arr_key] = value
        else:
            self.tabla_vars[dest] = value

    # ── ejecución ─────────────────────────────────────────────────────────

    def run(self):
        """Ejecuta los cuádruplos desde el inicio."""
        self._build_label_table()
        self.pc    = 0
        steps      = 0

        while self.pc < len(self.quads):
            if steps >= self.MAX_STEPS:
                raise InterpreterError(
                    "Error: se superó el límite de instrucciones (posible bucle infinito)"
                )
            steps += 1

            op, op1, op2, res = self.quads[self.pc]
            self.pc += 1  # avance por defecto (los saltos lo sobreescriben)

            self._execute(op, op1, op2, res)

    def _execute(self, op: str, op1: str, op2: str, res: str):
        """Ejecuta un único cuádruplo."""

        # ── Asignación simple ────────────────────────────────────────
        if op == '=':
            val = self._resolve(op1)
            self._store(res, val)

        # ── Negación unaria ──────────────────────────────────────────
        elif op == 'NEG':
            val = self._resolve(op1)
            self._store(res, -val)

        # ── Aritmética ───────────────────────────────────────────────
        elif op == '+':
            self._store(res, self._resolve(op1) + self._resolve(op2))
        elif op == '-':
            self._store(res, self._resolve(op1) - self._resolve(op2))
        elif op == '*':
            self._store(res, self._resolve(op1) * self._resolve(op2))
        elif op == '/':
            divisor = self._resolve(op2)
            if divisor == 0:
                raise InterpreterError("Error en tiempo de ejecución: división por cero")
            dividend = self._resolve(op1)
            # Comportamiento tipo C: división entera si ambos son int
            if isinstance(dividend, int) and isinstance(divisor, int):
                self._store(res, int(dividend / divisor))
            else:
                self._store(res, dividend / divisor)
        elif op == '%':
            self._store(res, int(self._resolve(op1)) % int(self._resolve(op2)))

        # ── Comparaciones ────────────────────────────────────────────
        elif op == '==':
            self._store(res, self._resolve(op1) == self._resolve(op2))
        elif op == '!=':
            self._store(res, self._resolve(op1) != self._resolve(op2))
        elif op == '<':
            self._store(res, self._resolve(op1) < self._resolve(op2))
        elif op == '<=':
            self._store(res, self._resolve(op1) <= self._resolve(op2))
        elif op == '>':
            self._store(res, self._resolve(op1) > self._resolve(op2))
        elif op == '>=':
            self._store(res, self._resolve(op1) >= self._resolve(op2))

        # ── Lógicos ──────────────────────────────────────────────────
        elif op == 'AND':
            self._store(res, bool(self._resolve(op1)) and bool(self._resolve(op2)))
        elif op == 'OR':
            self._store(res, bool(self._resolve(op1)) or bool(self._resolve(op2)))

        # ── Saltos ───────────────────────────────────────────────────
        elif op == 'JMP':
            if res not in self.tabla_labels:
                raise InterpreterError(f"Etiqueta desconocida: {res}")
            self.pc = self.tabla_labels[res]

        elif op == 'JMPF':
            val = self._resolve(op1)
            if not val:
                if res not in self.tabla_labels:
                    raise InterpreterError(f"Etiqueta desconocida: {res}")
                self.pc = self.tabla_labels[res]

        elif op == 'JMPT':
            val = self._resolve(op1)
            if val:
                if res not in self.tabla_labels:
                    raise InterpreterError(f"Etiqueta desconocida: {res}")
                self.pc = self.tabla_labels[res]

        # ── LABEL ────────────────────────────────────────────────────
        elif op == 'LABEL':
            pass  # ya fue indexada en _build_label_table

        # ── PRINT ────────────────────────────────────────────────────
        elif op == 'PRINT':
            val = self._resolve(op1)
            print(val)

        # ── LOAD (acceso a arreglo) ───────────────────────────────────
        elif op == 'LOAD':
            val = self._resolve(op1)
            self._store(res, val)

        # ── RETURN ───────────────────────────────────────────────────
        elif op == 'RETURN':
            # En programas sin función explícita, simplemente terminamos
            self.pc = len(self.quads)

        else:
            raise InterpreterError(f"Operación desconocida: {op}")
