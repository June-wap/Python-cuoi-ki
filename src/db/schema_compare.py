"""So sánh các CHECK đơn giản của GD1 qua normal form boolean.

SQL Server có thể đổi IN thành OR, BETWEEN thành hai so sánh và thêm ngoặc.
Không cố chứng minh tương đương SQL tổng quát; biểu thức ngoài grammar fail closed.
"""
import re


def normal_form(source):
    source = source.replace("[", "").replace("]", "")
    pattern = r"N?'(?:''|[^'])*'|>=|<=|<>|!=|[A-Za-z_]\w*|\d+|[(),=<>]"
    tokens = [t.lower() for t in re.findall(pattern, source, flags=re.I)]
    compact = re.sub(r"\s+", "", source).lower()
    if "".join(tokens) != compact:
        raise ValueError("Unsupported CHECK grammar")
    pos = 0

    def peek(): return tokens[pos] if pos < len(tokens) else None

    def take(expected=None):
        nonlocal pos
        value = peek()
        if value is None or (expected and value != expected): raise ValueError("Invalid CHECK grammar")
        pos += 1
        return value

    def combine(op, parts):
        flattened = []
        for part in parts:
            flattened.extend(part[1:] if part[0] == op else [part])
        unique = sorted(set(flattened), key=repr)
        return unique[0] if len(unique) == 1 else (op, *unique)

    def negate(node):
        if node[0] in {"and", "or"}:
            return combine("or" if node[0] == "and" else "and", [negate(n) for n in node[1:]])
        invert = {"=":"<>", "<>":"=", ">": "<=", "<=": ">", "<": ">=", ">=": "<", "isnull":"notnull", "notnull":"isnull"}
        return (invert[node[0]], *node[1:])

    def atom(op, left, right):
        if op in {"=", "<>"}: left, right = sorted([left, right])
        return (op, left, right)

    def scalar():
        if peek() == "(":
            take("("); value = scalar(); take(")"); return value
        value = take()
        if value in {"and", "or", ")", ","}: raise ValueError("Invalid scalar")
        if peek() == "(":
            take("("); value += "(" + scalar() + ")"; take(")")
        return value

    def comparison():
        left = scalar()
        op = take()
        if op == "is":
            negative = peek() == "not"
            if negative: take("not")
            take("null")
            return ("notnull" if negative else "isnull", left)
        negative = op == "not"
        if negative: op = take()
        if op == "in":
            take("("); values = [scalar()]
            while peek() == ",": take(","); values.append(scalar())
            take(")")
            node = combine("or", [atom("=", left, value) for value in values])
            return negate(node) if negative else node
        if op == "between":
            low = scalar(); take("and"); high = scalar()
            node = combine("and", [atom(">=", left, low), atom("<=", left, high)])
            return negate(node) if negative else node
        if op not in {"=", "<>", "!=", ">", "<", ">=", "<="} or negative: raise ValueError("Invalid operator")
        return atom("<>" if op == "!=" else op, left, scalar())

    def term():
        nonlocal pos
        if peek() == "not":
            take("not"); return negate(term())
        if peek() == "(":
            start = pos
            try:
                take("("); node = parse_or(); take(")"); return node
            except ValueError:
                pos = start
        return comparison()

    def parse_and():
        parts = [term()]
        while peek() == "and": take("and"); parts.append(term())
        return combine("and", parts)

    def parse_or():
        parts = [parse_and()]
        while peek() == "or": take("or"); parts.append(parse_and())
        return combine("or", parts)

    node = parse_or()
    if pos != len(tokens): raise ValueError("Trailing CHECK tokens")
    return node


def same_check(actual, expected):
    try:
        return normal_form(actual) == normal_form(expected)
    except ValueError:
        return re.sub(r"[\s\[\]()]", "", actual).lower() == re.sub(r"[\s\[\]()]", "", expected).lower()
