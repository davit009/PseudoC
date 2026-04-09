"""
lexer.py — Analizador léxico para PseudoC.

Tokeniza el código fuente carácter por carácter.
Soporta:
  - Palabras reservadas
  - Identificadores (max 80 chars)
  - Constantes: enteras, hexadecimales, reales, cadenas
  - Operadores relacionales, aritméticos y lógicos
  - Delimitadores
  - Comentarios de línea (//), multilínea (/* ... */) y ANIDADOS
  - Manejo de errores léxicos con número de línea
"""

import re

# ──────────────────────────────────────────────
# Palabras reservadas → tipo de token
# ──────────────────────────────────────────────
KEYWORDS = {
    'program': 'PR_PROGRAM',
    'int':     'PR_INT',
    'float':   'PR_FLOAT',
    'char':    'PR_CHAR',
    'if':      'PR_IF',
    'else':    'PR_ELSE',
    'for':     'PR_FOR',
    'while':   'PR_WHILE',
    'do':      'PR_DO',
    'return':  'PR_RETURN',
    'switch':  'PR_SWITCH',
    'printf':  'PR_PRINTF',
    'scanf':   'PR_SCANF',
}


class LexerError(Exception):
    """Excepción lanzada ante error léxico."""
    pass


class Token:
    """Representa un token con tipo, lexema y línea."""
    __slots__ = ('type', 'lexeme', 'line')

    def __init__(self, type_: str, lexeme: str, line: int):
        self.type   = type_
        self.lexeme = lexeme
        self.line   = line

    def __repr__(self):
        return f"Token({self.type}, {self.lexeme!r}, línea={self.line})"


class Lexer:
    """
    Analizador léxico de PseudoC.

    Uso:
        lexer = Lexer(source_code)
        tokens = lexer.tokenize()   # lista de Token
    """

    def __init__(self, source: str):
        self.source = source
        self.pos    = 0          # posición actual en la cadena fuente
        self.line   = 1          # contador de línea (para errores)
        self.tokens: list[Token] = []

    # ── helpers ──────────────────────────────────────────────────────────

    def _current(self) -> str:
        """Carácter actual sin avanzar; '' si hemos llegado al fin."""
        if self.pos < len(self.source):
            return self.source[self.pos]
        return ''

    def _peek(self, offset: int = 1) -> str:
        """Mira el carácter en pos+offset sin avanzar."""
        idx = self.pos + offset
        if idx < len(self.source):
            return self.source[idx]
        return ''

    def _advance(self) -> str:
        """Devuelve el carácter actual y avanza pos."""
        ch = self.source[self.pos]
        self.pos += 1
        if ch == '\n':
            self.line += 1
        return ch

    def _error(self, ch: str):
        raise LexerError(
            f"Error léxico en línea {self.line}: carácter inesperado '{ch}'"
        )

    # ── skip whitespace & comments ────────────────────────────────────────

    def _skip_whitespace_and_comments(self):
        """Salta espacios, tabs, saltos de línea y comentarios (anidados)."""
        while self.pos < len(self.source):
            ch = self._current()

            # Espacio en blanco
            if ch in (' ', '\t', '\r', '\n'):
                self._advance()

            # Comentario de línea: // hasta fin de línea
            elif ch == '/' and self._peek() == '/':
                self._advance()  # /
                self._advance()  # /
                while self.pos < len(self.source) and self._current() != '\n':
                    self._advance()

            # Comentario multilínea con soporte de anidamiento
            elif ch == '/' and self._peek() == '*':
                self._advance()  # /
                self._advance()  # *
                nivel = 1
                while self.pos < len(self.source) and nivel > 0:
                    c = self._current()
                    if c == '/' and self._peek() == '*':
                        self._advance()
                        self._advance()
                        nivel += 1
                    elif c == '*' and self._peek() == '/':
                        self._advance()
                        self._advance()
                        nivel -= 1
                    else:
                        self._advance()
            else:
                break

    # ── sub-scanners ──────────────────────────────────────────────────────

    def _read_string(self) -> Token:
        """Lee una cadena delimitada por comillas dobles."""
        start_line = self.line
        self._advance()  # consume la " de apertura
        buf = []
        while self.pos < len(self.source):
            ch = self._current()
            if ch == '"':
                self._advance()  # consume la " de cierre
                return Token('CONST_STR', ''.join(buf), start_line)
            if ch == '\n':
                self._error(ch)
            buf.append(self._advance())
        self._error('EOF')  # cadena sin cerrar

    def _read_number(self) -> Token:
        """
        Lee entero decimal, hexadecimal o real.
        Orden: hex → real → entero.
        """
        start_line = self.line
        ch = self._current()

        # ── Hexadecimal: 0x… ──────────────────────────────────────────
        if ch == '0' and self._peek() in ('x', 'X'):
            self._advance()  # 0
            self._advance()  # x / X
            buf = []
            while self._current() in '0123456789abcdefABCDEF':
                buf.append(self._advance())
            if not buf:
                self._error('x')
            return Token('CONST_HEX', '0x' + ''.join(buf), start_line)

        # ── Parte entera ──────────────────────────────────────────────
        int_buf = []
        while self._current().isdigit():
            int_buf.append(self._advance())

        # ── Real: dígitos[.dígitos][E[+|-]dígitos] ────────────────────
        frac_buf = []
        exp_buf  = []
        is_real  = False

        if self._current() == '.' and self._peek().isdigit():
            is_real = True
            self._advance()  # .
            while self._current().isdigit():
                frac_buf.append(self._advance())

        if self._current() in ('E', 'e'):
            is_real = True
            self._advance()  # E / e
            exp_buf.append('E')
            if self._current() in ('+', '-'):
                exp_buf.append(self._advance())
            while self._current().isdigit():
                exp_buf.append(self._advance())

        if is_real:
            lexeme = ''.join(int_buf)
            if frac_buf:
                lexeme += '.' + ''.join(frac_buf)
            lexeme += ''.join(exp_buf)
            return Token('CONST_REAL', lexeme, start_line)

        return Token('CONST_INT', ''.join(int_buf), start_line)

    def _read_identifier_or_keyword(self) -> Token:
        """Lee un identificador o palabra reservada."""
        start_line = self.line
        buf = []
        while self._current().isalnum() or self._current() == '_':
            buf.append(self._advance())
            if len(buf) > 80:
                self._error(self._current())
        lexeme = ''.join(buf)
        ttype  = KEYWORDS.get(lexeme, 'ID')
        return Token(ttype, lexeme, start_line)

    # ── tokenize ──────────────────────────────────────────────────────────

    def tokenize(self) -> list[Token]:
        """
        Punto de entrada principal.
        Recorre el fuente y devuelve la lista completa de Token.
        Lanza LexerError ante el primer error léxico.
        """
        while True:
            self._skip_whitespace_and_comments()
            if self.pos >= len(self.source):
                break

            ch         = self._current()
            start_line = self.line

            # ── Cadena ────────────────────────────────────────────────
            if ch == '"':
                self.tokens.append(self._read_string())
                continue

            # ── Número ────────────────────────────────────────────────
            if ch.isdigit():
                self.tokens.append(self._read_number())
                continue

            # ── Identificador / palabra reservada ─────────────────────
            if ch.isalpha() or ch == '_':
                self.tokens.append(self._read_identifier_or_keyword())
                continue

            # ── Operadores de dos caracteres ──────────────────────────
            two = ch + self._peek()

            if two in ('==', '!=', '<=', '>='):
                self._advance(); self._advance()
                self.tokens.append(Token('RELOP', two, start_line))
                continue

            if two in ('||', '&&'):
                self._advance(); self._advance()
                self.tokens.append(Token('LOGOP', two, start_line))
                continue

            # ── Operadores de un carácter ─────────────────────────────
            if ch == '<':
                self._advance()
                self.tokens.append(Token('RELOP', '<', start_line))
                continue

            if ch == '>':
                self._advance()
                self.tokens.append(Token('RELOP', '>', start_line))
                continue

            if ch == '=':
                self._advance()
                self.tokens.append(Token('ASSIGN', '=', start_line))
                continue

            if ch in ('+', '-', '*', '/', '%'):
                self._advance()
                self.tokens.append(Token('AROP', ch, start_line))
                continue

            # ── Delimitadores ─────────────────────────────────────────
            if ch in ('(', ')', '[', ']', '{', '}', ';', ','):
                self._advance()
                self.tokens.append(Token('DELIM', ch, start_line))
                continue

            # ── Error léxico ──────────────────────────────────────────
            self._advance()
            self._error(ch)

        return self.tokens


# ──────────────────────────────────────────────
# Funciones de utilidad para consultas
# ──────────────────────────────────────────────

def get_identifiers(tokens: list[Token]) -> list[str]:
    return list(dict.fromkeys(t.lexeme for t in tokens if t.type == 'ID'))

def get_const_int(tokens: list[Token]) -> list[str]:
    return list(dict.fromkeys(t.lexeme for t in tokens if t.type == 'CONST_INT'))

def get_const_real(tokens: list[Token]) -> list[str]:
    return list(dict.fromkeys(t.lexeme for t in tokens if t.type == 'CONST_REAL'))

def get_const_hex(tokens: list[Token]) -> list[str]:
    return list(dict.fromkeys(t.lexeme for t in tokens if t.type == 'CONST_HEX'))

def get_strings(tokens: list[Token]) -> list[str]:
    return list(dict.fromkeys(t.lexeme for t in tokens if t.type == 'CONST_STR'))

def get_arop(tokens: list[Token]) -> list[str]:
    return list(dict.fromkeys(t.lexeme for t in tokens if t.type == 'AROP'))

def get_logop(tokens: list[Token]) -> list[str]:
    return list(dict.fromkeys(t.lexeme for t in tokens if t.type == 'LOGOP'))

def get_keywords(tokens: list[Token]) -> list[str]:
    return list(dict.fromkeys(t.lexeme for t in tokens if t.type.startswith('PR_')))

def get_delimiters(tokens: list[Token]) -> list[str]:
    return list(dict.fromkeys(t.lexeme for t in tokens if t.type == 'DELIM'))
