"""Basic software metrics for a Python file: size, cyclomatic complexity, Halstead."""
import ast, io, keyword, math, sys, tokenize


def size_metrics(path):
    lines = open(path).read().splitlines()
    blank = sum(1 for l in lines if not l.strip())
    toks = list(tokenize.generate_tokens(io.StringIO("\n".join(lines) + "\n").readline))
    code_lines = {t.start[0] for t in toks if t.type not in (
        tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT,
        tokenize.ENDMARKER, tokenize.STRING)} | {
        t.start[0] for t in toks if t.type == tokenize.STRING and t.line.strip() != t.string.strip()}
    sloc = len(code_lines)
    comment = len(lines) - blank - sloc
    return len(lines), blank, comment, sloc


def cyclomatic(path):
    """V(G) = number of decision points + 1, for every function and method."""
    tree, result = ast.parse(open(path).read()), {}

    def g_of(fn):
        g = 1
        for n in ast.walk(fn):
            if isinstance(n, (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.IfExp, ast.comprehension)):
                g += 1
            elif isinstance(n, ast.BoolOp):
                g += len(n.values) - 1
        return g

    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            result[node.name] = g_of(node)
        elif isinstance(node, ast.ClassDef):
            for sub in node.body:
                if isinstance(sub, ast.FunctionDef):
                    result[node.name + "." + sub.name] = g_of(sub)
    return result


def halstead(path):
    ops, operands = [], []
    for t in tokenize.generate_tokens(open(path).readline):
        if t.type == tokenize.OP or (t.type == tokenize.NAME and keyword.iskeyword(t.string)):
            ops.append(t.string)
        elif t.type in (tokenize.NAME, tokenize.NUMBER, tokenize.STRING):
            operands.append(t.string)
    n1, n2, N1, N2 = len(set(ops)), len(set(operands)), len(ops), len(operands)
    n, N = n1 + n2, N1 + N2
    volume = N * math.log2(n)
    difficulty = (n1 / 2) * (N2 / n2)
    return n1, n2, N1, N2, n, N, volume, difficulty, difficulty * volume


if __name__ == "__main__":
    for f in sys.argv[1:]:
        total, blank, comment, sloc = size_metrics(f)
        print(f, "total", total, "blank", blank, "comment", comment, "SLOC", sloc)
        cc = cyclomatic(f)
        for name, g in cc.items():
            print("  V(G)", g, name)
        print("  Halstead n1,n2,N1,N2,n,N,V,D,E =", [round(x, 2) for x in halstead(f)])
