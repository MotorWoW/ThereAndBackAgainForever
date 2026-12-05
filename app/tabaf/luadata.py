"""A reader for Lua *data*: WoW SavedVariables files and OpenMap's generated data tables.

Handles table constructors, strings (all Lua escapes, long brackets), numbers (decimal, hex,
exponents, inf/nan as WoW writes them), booleans, nil, comments, `local NAME = value`,
`NAME = value` and dotted assignments such as `ns.MapExplore = {...}`. Identifiers that name an
earlier `local` are resolved, so OpenMap's Labels.lua (which shares colour tables) works. It does
not run code: function calls and operators other than unary minus raise LuaDataError.

Tables come back as lists when their keys are exactly 1..n, otherwise as dicts (int / str / float /
bool keys). `nil` positional entries keep their slot, so { nil, 2, 3 } is {2: 2, 3: 3}.
"""

import math
import re

__all__ = ["LuaDataError", "parse", "parse_file", "load_namespace", "as_list"]


class LuaDataError(ValueError):
    pass


_TOKEN = re.compile(
    r"""
    (?P<ws>[ \t\r\n]+)
  | (?P<comment>--)
  | (?P<long>\[=*\[)
  | (?P<num>0[xX][0-9a-fA-F]+(?:\.[0-9a-fA-F]*)?(?:[pP][+-]?\d+)?|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)
  | (?P<name>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<str>["'])
  | (?P<op>\.\.\.|==|~=|<=|>=|\.\.|[{}\[\]=,;.\-+*/%^#<>():])
    """,
    re.VERBOSE,
)

_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "a": "\a", "b": "\b", "f": "\f", "v": "\v",
            "\\": "\\", '"': '"', "'": "'", "\n": "\n"}


class _Lexer:
    def __init__(self, src):
        self.src = src
        self.pos = 0
        self.tokens = []
        self._lex()
        self.i = 0

    def _err(self, msg, pos=None):
        pos = self.pos if pos is None else pos
        line = self.src.count("\n", 0, pos) + 1
        raise LuaDataError("%s (line %d)" % (msg, line))

    def _long_bracket(self, start):
        m = re.compile(r"\[(=*)\[").match(self.src, start)
        level = m.group(1)
        close = "]" + level + "]"
        end = self.src.find(close, m.end())
        if end < 0:
            self._err("unfinished long bracket", start)
        body = self.src[m.end():end]
        if body.startswith("\r\n"):
            body = body[2:]
        elif body.startswith("\n"):
            body = body[1:]
        return body, end + len(close)

    def _string(self, start):
        quote = self.src[start]
        i = start + 1
        out = []
        src = self.src
        n = len(src)
        while True:
            if i >= n:
                self._err("unfinished string", start)
            c = src[i]
            if c == quote:
                return "".join(out), i + 1
            if c == "\n":
                self._err("newline in string", start)
            if c != "\\":
                j = i
                while j < n and src[j] not in (quote, "\\", "\n"):
                    j += 1
                out.append(src[i:j])
                i = j
                continue
            i += 1
            if i >= n:
                self._err("unfinished string", start)
            e = src[i]
            if e in _ESCAPES:
                out.append(_ESCAPES[e])
                i += 1
            elif e == "\r":
                out.append("\n")
                i += 2 if src[i + 1:i + 2] == "\n" else 1
            elif e == "x":
                out.append(chr(int(src[i + 1:i + 3], 16)))
                i += 3
            elif e == "z":
                i += 1
                while i < n and src[i] in " \t\r\n":
                    i += 1
            elif e.isdigit():
                j = i
                while j < n and j < i + 3 and src[j].isdigit():
                    j += 1
                out.append(chr(int(src[i:j])))
                i = j
            elif e == "u" and src[i + 1:i + 2] == "{":
                j = src.index("}", i)
                out.append(chr(int(src[i + 2:j], 16)))
                i = j + 1
            else:
                self._err("bad escape \\%s" % e, i)
        # unreachable

    def _lex(self):
        src = self.src
        n = len(src)
        pos = 0
        toks = self.tokens
        while pos < n:
            m = _TOKEN.match(src, pos)
            if not m:
                self.pos = pos
                self._err("unexpected character %r" % src[pos])
            kind = m.lastgroup
            if kind == "ws":
                pos = m.end()
            elif kind == "comment":
                p = m.end()
                if src.startswith("[", p) and re.match(r"\[=*\[", src[p:]):
                    _, pos = self._long_bracket(p)
                else:
                    nl = src.find("\n", p)
                    pos = n if nl < 0 else nl + 1
            elif kind == "long":
                body, pos = self._long_bracket(pos)
                toks.append(("str", body, m.start()))
            elif kind == "str":
                s, pos = self._string(pos)
                toks.append(("str", s, m.start()))
            elif kind == "num":
                text = m.group()
                toks.append(("num", _number(text), m.start()))
                pos = m.end()
            elif kind == "name":
                toks.append(("name", m.group(), m.start()))
                pos = m.end()
            else:
                toks.append(("op", m.group(), m.start()))
                pos = m.end()
        toks.append(("eof", None, n))

    def peek(self, k=0):
        return self.tokens[self.i + k]

    def next(self):
        t = self.tokens[self.i]
        self.i += 1
        return t

    def expect(self, kind, value=None):
        t = self.next()
        if t[0] != kind or (value is not None and t[1] != value):
            self.pos = t[2]
            self._err("expected %s, got %r" % (value or kind, t[1]))
        return t

    def accept(self, kind, value=None):
        t = self.tokens[self.i]
        if t[0] == kind and (value is None or t[1] == value):
            self.i += 1
            return t
        return None


def _number(text):
    t = text.lower()
    if t.startswith("0x"):
        if "." in t or "p" in t:
            return float.fromhex(t)
        return int(t, 16)
    if any(c in t for c in ".e"):
        v = float(t)
        return v
    return int(t)


_NIL = object()
_KEYWORDS_STOP = {"function", "if", "for", "while", "repeat", "return", "do", "end", "then", "else", "elseif"}


class _Parser:
    def __init__(self, src):
        self.lx = _Lexer(src)
        self.locals = {"math": None}
        self.globals = {}

    def err(self, msg):
        t = self.lx.peek()
        self.lx.pos = t[2]
        self.lx._err(msg)

    # value := table | string | number | true | false | nil | -value | NAME | ...
    def value(self):
        lx = self.lx
        t = lx.next()
        kind, v = t[0], t[1]
        if kind == "str":
            return v
        if kind == "num":
            return v
        if kind == "op":
            if v == "{":
                return self.table()
            if v == "-":
                x = self.value()
                if isinstance(x, (int, float)) and not isinstance(x, bool):
                    return -x
                self.err("unary minus on a non-number")
            if v == "...":
                return _NIL
            if v == "(":
                x = self.value()
                lx.expect("op", ")")
                return x
            lx.pos = t[2]
            lx._err("unexpected %r" % v)
        if kind == "name":
            if v == "true":
                return True
            if v == "false":
                return False
            if v == "nil":
                return _NIL
            if v == "math" and lx.accept("op", "."):
                field = lx.expect("name")[1]
                if field == "huge":
                    return math.inf
                if field == "pi":
                    return math.pi
                self.err("unsupported math.%s" % field)
            # a reference to an earlier local / global
            if lx.peek()[0] == "op" and lx.peek()[1] in ("(", ":"):
                self.err("function calls are not data")
            if v in self.locals:
                return self.locals[v]
            if v in self.globals:
                return self.globals[v]
            if v in ("inf",):
                return math.inf
            if v in ("nan",):
                return math.nan
            return _NIL
        lx.pos = t[2]
        lx._err("unexpected end of input")

    def table(self):
        lx = self.lx
        out = {}
        n = 0
        while True:
            if lx.accept("op", "}"):
                break
            t = lx.peek()
            if t[0] == "op" and t[1] == "[" and not (lx.peek(1)[0] == "op" and lx.peek(1)[1] == "["):
                lx.next()
                key = self.value()
                lx.expect("op", "]")
                lx.expect("op", "=")
                val = self.value()
                if key is _NIL:
                    self.err("nil table key")
                if isinstance(key, float) and key.is_integer():
                    key = int(key)
                if val is not _NIL:
                    out[key] = val
            elif t[0] == "name" and lx.peek(1)[0] == "op" and lx.peek(1)[1] == "=":
                lx.next()
                lx.next()
                val = self.value()
                if val is not _NIL:
                    out[t[1]] = val
            else:
                val = self.value()
                n += 1
                if val is not _NIL:
                    out[n] = val
            if not (lx.accept("op", ",") or lx.accept("op", ";")):
                lx.expect("op", "}")
                break
        keys = list(out.keys())
        if keys and all(isinstance(k, int) and not isinstance(k, bool) for k in keys):
            if sorted(keys) == list(range(1, len(keys) + 1)):
                return [out[i] for i in range(1, len(keys) + 1)]
        if not keys:
            return []
        return out

    def target(self):
        """NAME or NAME.field.field (assignment target); returns the path"""
        lx = self.lx
        path = [lx.expect("name")[1]]
        while True:
            if lx.accept("op", "."):
                path.append(lx.expect("name")[1])
            elif lx.peek()[0] == "op" and lx.peek()[1] == "[":
                lx.next()
                path.append(self.value())
                lx.expect("op", "]")
            else:
                return path

    def chunk(self):
        lx = self.lx
        while lx.peek()[0] != "eof":
            if lx.accept("op", ";"):
                continue
            t = lx.peek()
            if t[0] == "name" and t[1] == "local":
                lx.next()
                if lx.peek()[0] == "name" and lx.peek()[1] == "function":
                    self.err("functions are not data")
                names = [lx.expect("name")[1]]
                while lx.accept("op", ","):
                    names.append(lx.expect("name")[1])
                values = []
                if lx.accept("op", "="):
                    values.append(self.value())
                    while lx.accept("op", ","):
                        values.append(self.value())
                for i, name in enumerate(names):
                    v = values[i] if i < len(values) else _NIL
                    self.locals[name] = None if v is _NIL else v
                continue
            if t[0] == "name" and t[1] in _KEYWORDS_STOP:
                self.err("statement %r is not data" % t[1])
            path = self.target()
            lx.expect("op", "=")
            val = self.value()
            val = None if val is _NIL else val
            root = path[0]
            if len(path) == 1:
                self.globals[root] = val
                continue
            base = self.locals.get(root) if root in self.locals else self.globals.get(root)
            if not isinstance(base, dict):
                base = {} if base is None or base == [] else base
                if root in self.locals:
                    self.locals[root] = base
                else:
                    self.globals[root] = base
            node = base
            for key in path[1:-1]:
                nxt = node.get(key) if isinstance(node, dict) else None
                if not isinstance(nxt, dict):
                    nxt = {}
                    node[key] = nxt
                node = nxt
            node[path[-1]] = val
        return self


def parse(src):
    """Parse a data chunk. Returns (globals, locals): dicts of what it assigned."""
    p = _Parser(src).chunk()
    return p.globals, p.locals


def parse_file(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        src = f.read()
    if src.startswith("﻿"):
        src = src[1:]
    return parse(src)


def load_namespace(path, ns_name="ns"):
    """An OpenMap data file (`local _, ns = ...` then `ns.X = {...}`): the fields it set on ns."""
    _, loc = parse_file(path)
    ns = loc.get(ns_name)
    return ns if isinstance(ns, dict) else {}


def as_list(v):
    """A Lua array that may have come back as a dict (holes) or a list: always a list (None for holes)."""
    if v is None:
        return []
    if isinstance(v, list):
        return v
    if isinstance(v, dict):
        ints = [k for k in v if isinstance(k, int) and not isinstance(k, bool)]
        if not ints:
            return []
        return [v.get(i) for i in range(1, max(ints) + 1)]
    return [v]
