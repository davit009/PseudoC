"""
parser.py — Analizador sintáctico descendente recursivo para PseudoC.

Construye un árbol sintáctico abstracto (AST) a partir de la lista de tokens
producida por el Lexer.  Cada nodo del AST es un diccionario Python con la
clave 'node' que identifica el tipo de nodo y campos adicionales según el
tipo.

No importa ni depende de codegen.py.
"""

from lexer import Token


# ──────────────────────────────────────────────
# Excepción de error sintáctico
# ──────────────────────────────────────────────

class ParserError(Exception):
    pass


# ──────────────────────────────────────────────
# Parser
# ──────────────────────────────────────────────

class Parser:
    """
    Parser descendente recursivo para PseudoC.

    Uso:
        parser = Parser(tokens)
        ast    = parser.parse()   # nodo raíz del AST (dict)
    """

    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos    = 0

    # ── helpers ──────────────────────────────────────────────────────────

    def _current(self) -> Token | None:
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def _peek_type(self) -> str:
        t = self._current()
        return t.type if t else 'EOF'

    def _peek_lexeme(self) -> str:
        t = self._current()
        return t.lexeme if t else ''

    def _advance(self) -> Token:
        t = self.tokens[self.pos]
        self.pos += 1
        return t

    def _expect_type(self, expected_type: str) -> Token:
        t = self._current()
        if t is None:
            raise ParserError(
                f"Error sintáctico: se esperaba {expected_type}, se encontró EOF"
            )
        if t.type != expected_type:
            raise ParserError(
                f"Error sintáctico en línea {t.line}: "
                f"se esperaba {expected_type}, se encontró {t.type} ('{t.lexeme}')"
            )
        return self._advance()

    def _expect_delim(self, ch: str) -> Token:
        t = self._current()
        if t is None:
            raise ParserError(
                f"Error sintáctico: se esperaba '{ch}', se encontró EOF"
            )
        if t.type != 'DELIM' or t.lexeme != ch:
            raise ParserError(
                f"Error sintáctico en línea {t.line}: "
                f"se esperaba '{ch}', se encontró '{t.lexeme}'"
            )
        return self._advance()

    def _expect_keyword(self, kw_type: str) -> Token:
        t = self._current()
        if t is None:
            raise ParserError(
                f"Error sintáctico: se esperaba {kw_type}, se encontró EOF"
            )
        if t.type != kw_type:
            raise ParserError(
                f"Error sintáctico en línea {t.line}: "
                f"se esperaba {kw_type}, se encontró {t.type} ('{t.lexeme}')"
            )
        return self._advance()

    # ── entry point ───────────────────────────────────────────────────────

    def parse(self) -> dict:
        """Punto de entrada: analiza el programa completo."""
        node = self._programa()
        # Verificar que no queden tokens sin consumir
        if self._current() is not None:
            t = self._current()
            raise ParserError(
                f"Error sintáctico en línea {t.line}: "
                f"token inesperado '{t.lexeme}' al final del archivo"
            )
        return node

    # ── non-terminals ─────────────────────────────────────────────────────

    def _programa(self) -> dict:
        """programa → 'program' ID '{' lista_decl lista_sent '}'"""
        self._expect_keyword('PR_PROGRAM')
        name_tok = self._expect_type('ID')
        self._expect_delim('{')
        decls = self._lista_decl()
        stmts = self._lista_sent()
        self._expect_delim('}')
        return {'node': 'programa', 'name': name_tok.lexeme,
                'decls': decls, 'stmts': stmts}

    def _lista_decl(self) -> list:
        """lista_decl → declaracion lista_decl | ε"""
        decls = []
        while self._peek_type() in ('PR_INT', 'PR_FLOAT', 'PR_CHAR'):
            decls.append(self._declaracion())
        return decls

    def _declaracion(self) -> dict:
        """declaracion → tipo lista_vars ';'"""
        tipo = self._tipo()
        vars_ = self._lista_vars()
        self._expect_delim(';')
        return {'node': 'declaracion', 'tipo': tipo, 'vars': vars_}

    def _tipo(self) -> str:
        """tipo → 'int' | 'float' | 'char'"""
        t = self._current()
        if t and t.type in ('PR_INT', 'PR_FLOAT', 'PR_CHAR'):
            self._advance()
            return t.lexeme
        raise ParserError(
            f"Error sintáctico en línea {t.line if t else '?'}: "
            f"se esperaba tipo (int/float/char), se encontró '{t.lexeme if t else 'EOF'}'"
        )

    def _lista_vars(self) -> list:
        """lista_vars → ID ('[' CONST_INT ']')? (',' lista_vars)?"""
        vars_ = []
        name_tok = self._expect_type('ID')
        size = None
        if self._peek_type() == 'DELIM' and self._peek_lexeme() == '[':
            self._advance()  # [
            size_tok = self._expect_type('CONST_INT')
            size = size_tok.lexeme
            self._expect_delim(']')
        vars_.append({'name': name_tok.lexeme, 'size': size})
        while self._peek_type() == 'DELIM' and self._peek_lexeme() == ',':
            self._advance()  # ,
            name_tok = self._expect_type('ID')
            size = None
            if self._peek_type() == 'DELIM' and self._peek_lexeme() == '[':
                self._advance()  # [
                size_tok = self._expect_type('CONST_INT')
                size = size_tok.lexeme
                self._expect_delim(']')
            vars_.append({'name': name_tok.lexeme, 'size': size})
        return vars_

    def _lista_sent(self) -> list:
        """lista_sent → sentencia lista_sent | ε"""
        stmts = []
        while True:
            t = self._current()
            if t is None:
                break
            # Condiciones de FOLLOW(lista_sent) → terminamos
            if t.type == 'DELIM' and t.lexeme == '}':
                break
            stmt = self._sentencia()
            if stmt is not None:
                stmts.append(stmt)
        return stmts

    def _sentencia(self) -> dict | None:
        """
        sentencia → asignacion | if_sent | for_sent | while_sent
                  | do_while | return_sent | printf_sent | ';'
        """
        t = self._current()
        if t is None:
            return None

        if t.type == 'PR_IF':
            return self._if_sent()
        if t.type == 'PR_FOR':
            return self._for_sent()
        if t.type == 'PR_WHILE':
            return self._while_sent()
        if t.type == 'PR_DO':
            return self._do_while()
        if t.type == 'PR_RETURN':
            return self._return_sent()
        if t.type == 'PR_PRINTF':
            return self._printf_sent()
        if t.type == 'DELIM' and t.lexeme == ';':
            self._advance()
            return {'node': 'empty_stmt'}
        if t.type == 'ID':
            return self._asignacion()

        raise ParserError(
            f"Error sintáctico en línea {t.line}: "
            f"sentencia inesperada '{t.lexeme}'"
        )

    def _asignacion(self) -> dict:
        """asignacion → ID ('[' expresion ']')? '=' expresion ';'"""
        id_tok = self._expect_type('ID')
        index  = None
        if self._peek_type() == 'DELIM' and self._peek_lexeme() == '[':
            self._advance()  # [
            index = self._expresion()
            self._expect_delim(']')
        self._expect_type('ASSIGN')
        expr = self._expresion()
        self._expect_delim(';')
        return {'node': 'asignacion', 'id': id_tok.lexeme,
                'index': index, 'expr': expr, 'line': id_tok.line}

    def _if_sent(self) -> dict:
        """if_sent → 'if' '(' condicion ')' bloque ('else' bloque)?"""
        self._expect_keyword('PR_IF')
        self._expect_delim('(')
        cond = self._condicion()
        self._expect_delim(')')
        then_block = self._bloque()
        else_block = None
        if self._peek_type() == 'PR_ELSE':
            self._advance()
            else_block = self._bloque()
        return {'node': 'if_sent', 'cond': cond,
                'then': then_block, 'else': else_block}

    def _for_sent(self) -> dict:
        """for_sent → 'for' '(' asignacion condicion ';' asig_for ')' bloque"""
        self._expect_keyword('PR_FOR')
        self._expect_delim('(')
        init = self._asignacion()          # asignacion ya consume ';'
        cond = self._condicion()
        self._expect_delim(';')
        # asig_for es una asignación sin ';' al final
        update = self._asig_for()
        self._expect_delim(')')
        body = self._bloque()
        return {'node': 'for_sent', 'init': init, 'cond': cond,
                'update': update, 'body': body}

    def _asig_for(self) -> dict:
        """Asignación dentro del for (sin ';' al final)."""
        id_tok = self._expect_type('ID')
        index  = None
        if self._peek_type() == 'DELIM' and self._peek_lexeme() == '[':
            self._advance()
            index = self._expresion()
            self._expect_delim(']')
        self._expect_type('ASSIGN')
        expr = self._expresion()
        return {'node': 'asignacion', 'id': id_tok.lexeme,
                'index': index, 'expr': expr, 'line': id_tok.line}

    def _while_sent(self) -> dict:
        """while_sent → 'while' '(' condicion ')' bloque"""
        self._expect_keyword('PR_WHILE')
        self._expect_delim('(')
        cond = self._condicion()
        self._expect_delim(')')
        body = self._bloque()
        return {'node': 'while_sent', 'cond': cond, 'body': body}

    def _do_while(self) -> dict:
        """do_while → 'do' bloque 'while' '(' condicion ')' ';'"""
        self._expect_keyword('PR_DO')
        body = self._bloque()
        self._expect_keyword('PR_WHILE')
        self._expect_delim('(')
        cond = self._condicion()
        self._expect_delim(')')
        self._expect_delim(';')
        return {'node': 'do_while', 'body': body, 'cond': cond}

    def _printf_sent(self) -> dict:
        """printf_sent → 'printf' '(' CONST_STR ')' ';'"""
        self._expect_keyword('PR_PRINTF')
        self._expect_delim('(')
        str_tok = self._expect_type('CONST_STR')
        self._expect_delim(')')
        self._expect_delim(';')
        return {'node': 'printf_sent', 'value': str_tok.lexeme}

    def _return_sent(self) -> dict:
        """return_sent → 'return' expresion ';'"""
        self._expect_keyword('PR_RETURN')
        expr = self._expresion()
        self._expect_delim(';')
        return {'node': 'return_sent', 'expr': expr}

    def _bloque(self) -> dict:
        """bloque → '{' lista_sent '}' | sentencia"""
        if self._peek_type() == 'DELIM' and self._peek_lexeme() == '{':
            self._advance()  # {
            stmts = self._lista_sent()
            self._expect_delim('}')
            return {'node': 'bloque', 'stmts': stmts}
        # bloque de una sola sentencia
        stmt = self._sentencia()
        return {'node': 'bloque', 'stmts': [stmt] if stmt else []}

    def _condicion(self) -> dict:
        """condicion → expresion RELOP expresion (LOGOP condicion)?"""
        left  = self._expresion()
        relop = self._expect_type('RELOP')
        right = self._expresion()
        node  = {'node': 'condicion', 'left': left,
                 'op': relop.lexeme, 'right': right, 'next': None}
        if self._peek_type() == 'LOGOP':
            logop = self._advance()
            rest  = self._condicion()
            node['next'] = {'logop': logop.lexeme, 'cond': rest}
        return node

    def _expresion(self) -> dict:
        """expresion → termino (('+' | '-') termino)*"""
        left = self._termino()
        while (self._peek_type() == 'AROP'
               and self._peek_lexeme() in ('+', '-')):
            op   = self._advance()
            right = self._termino()
            left  = {'node': 'binop', 'op': op.lexeme, 'left': left, 'right': right}
        return left

    def _termino(self) -> dict:
        """termino → factor (('*' | '/' | '%') factor)*"""
        left = self._factor()
        while (self._peek_type() == 'AROP'
               and self._peek_lexeme() in ('*', '/', '%')):
            op   = self._advance()
            right = self._factor()
            left  = {'node': 'binop', 'op': op.lexeme, 'left': left, 'right': right}
        return left

    def _factor(self) -> dict:
        """factor → '-'? (ID ('[' expresion ']')? | CONST_INT | CONST_REAL | CONST_HEX | '(' expresion ')')"""
        negated = False
        if self._peek_type() == 'AROP' and self._peek_lexeme() == '-':
            self._advance()
            negated = True

        t = self._current()
        if t is None:
            raise ParserError("Error sintáctico: se esperaba factor, se encontró EOF")

        if t.type == 'ID':
            self._advance()
            index = None
            if self._peek_type() == 'DELIM' and self._peek_lexeme() == '[':
                self._advance()  # [
                index = self._expresion()
                self._expect_delim(']')
            node = {'node': 'id', 'name': t.lexeme, 'index': index}

        elif t.type == 'CONST_INT':
            self._advance()
            node = {'node': 'const', 'type': 'int', 'value': t.lexeme}

        elif t.type == 'CONST_REAL':
            self._advance()
            node = {'node': 'const', 'type': 'real', 'value': t.lexeme}

        elif t.type == 'CONST_HEX':
            self._advance()
            node = {'node': 'const', 'type': 'hex', 'value': t.lexeme}

        elif t.type == 'DELIM' and t.lexeme == '(':
            self._advance()  # (
            node = self._expresion()
            self._expect_delim(')')

        else:
            raise ParserError(
                f"Error sintáctico en línea {t.line}: "
                f"factor inesperado '{t.lexeme}'"
            )

        if negated:
            node = {'node': 'neg', 'expr': node}
        return node
