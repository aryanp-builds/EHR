"""
Access policies -> Linear Secret Sharing Scheme (LSSS) matrices.

CP-ABE encrypts under a monotone boolean access policy such as::

    (Doctor or Nurse) and (Floor:3 or Floor:4)

To use such a policy inside the pairing-based scheme it must be converted into
an LSSS matrix ``(M, rho)`` where each row of ``M`` is a vector over Z_r and
``rho`` maps the row to an attribute.  We use the standard Lewko-Waters
algorithm for converting a monotone boolean formula (AND/OR gates) into an LSSS
matrix (Lewko & Waters, "Decentralizing Attribute-Based Encryption",
EUROCRYPT 2011, Appendix G).

This module also provides:

* a small parser for the policy language (attributes, ``and``, ``or``,
  parentheses, and numeric range attributes like ``Floor in 2-5``),
* modular linear algebra over Z_r to test whether an attribute set satisfies a
  policy and to compute the reconstruction coefficients used in decryption.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from ehr.common.bls import CURVE_ORDER

P = CURVE_ORDER  # field modulus for the LSSS (the BLS scalar field order)


# ===========================================================================
# Policy AST + parser
# ===========================================================================
@dataclass
class Node:
    kind: str                       # "leaf" | "and" | "or"
    attribute: Optional[str] = None
    left: Optional["Node"] = None
    right: Optional["Node"] = None


_TOKEN_RE = re.compile(r"\s*(\(|\)|\band\b|\bor\b|\bAND\b|\bOR\b|[^()\s]+)")


def _tokenize(policy: str) -> List[str]:
    tokens, pos = [], 0
    while pos < len(policy):
        m = _TOKEN_RE.match(policy, pos)
        if not m:
            break
        tok = m.group(1)
        pos = m.end()
        tokens.append(tok)
    return tokens


def _expand_ranges(policy: str) -> str:
    """Expand ``Attr in a-b`` into an OR of the qualifying values.

    Matches OpenABE's numeric-range semantics (**exclusive** of both bounds, as
    the paper states for ``Floor in (2-5)``: "Floor > 2 and Floor < 5"), so this
    pure-Python backend and the OpenABE backend behave identically::

        Floor in 2-5  ->  (Floor:3 or Floor:4)

    Attributes of the form ``Attr:value`` are then treated as plain string
    attributes downstream.
    """
    def repl(m: re.Match) -> str:
        name, lo, hi = m.group(1), int(m.group(2)), int(m.group(3))
        values = list(range(lo + 1, hi))          # exclusive both ends
        if not values:
            return f"{name}:__never__"            # empty range never satisfied
        vals = " or ".join(f"{name}:{v}" for v in values)
        return f"( {vals} )"

    return re.sub(r"([A-Za-z_][\w]*)\s+in\s+(\d+)\s*-\s*(\d+)", repl, policy)


class _Parser:
    """Recursive-descent parser: OR has lowest precedence, then AND."""

    def __init__(self, tokens: List[str]):
        self.toks = tokens
        self.i = 0

    def peek(self) -> Optional[str]:
        return self.toks[self.i] if self.i < len(self.toks) else None

    def next(self) -> str:
        t = self.toks[self.i]
        self.i += 1
        return t

    def parse(self) -> Node:
        node = self._or()
        if self.i != len(self.toks):
            raise ValueError(f"trailing tokens in policy: {self.toks[self.i:]}")
        return node

    def _or(self) -> Node:
        node = self._and()
        while (t := self.peek()) and t.lower() == "or":
            self.next()
            node = Node("or", left=node, right=self._and())
        return node

    def _and(self) -> Node:
        node = self._atom()
        while (t := self.peek()) and t.lower() == "and":
            self.next()
            node = Node("and", left=node, right=self._atom())
        return node

    def _atom(self) -> Node:
        t = self.peek()
        if t == "(":
            self.next()
            node = self._or()
            if self.peek() != ")":
                raise ValueError("missing closing parenthesis")
            self.next()
            return node
        if t in (")", None) or t.lower() in ("and", "or"):
            raise ValueError(f"unexpected token: {t!r}")
        return Node("leaf", attribute=self.next())


def parse_policy(policy: str) -> Node:
    """Parse a policy string into an AST, expanding numeric ranges first."""
    tokens = _tokenize(_expand_ranges(policy))
    if not tokens:
        raise ValueError("empty policy")
    return _Parser(tokens).parse()


# ===========================================================================
# Lewko-Waters: boolean formula -> LSSS matrix
# ===========================================================================
@dataclass
class LsssMatrix:
    rows: List[List[int]]          # each row is a vector over Z_P
    rho: List[str]                 # rho[i] = attribute labelling row i
    cols: int

    def satisfying_rows(self, attributes: Sequence[str]) -> List[int]:
        s = set(attributes)
        return [i for i, a in enumerate(self.rho) if a in s]


def policy_to_lsss(node: Node) -> LsssMatrix:
    """Convert a policy AST to an LSSS matrix via the Lewko-Waters algorithm.

    Each gate is processed with a running counter ``c`` = current vector width.
    * OR gate: both children inherit the parent's vector (unchanged width).
    * AND gate: left child = parent||(1), right child = (0..0)||(-1); width += 1.
    Leaves collect their final vectors; all vectors are zero-padded to the same
    width to form the matrix rows.
    """
    rows: List[List[int]] = []
    rho: List[str] = []
    counter = [1]  # mutable; current width c (start with the 1-D vector (1))

    def pad(vec: List[int], width: int) -> List[int]:
        return vec + [0] * (width - len(vec))

    def walk(n: Node, vec: List[int]):
        if n.kind == "leaf":
            rows.append(list(vec))
            rho.append(n.attribute)
            return
        if n.kind == "or":
            walk(n.left, list(vec))
            walk(n.right, list(vec))
            return
        # AND gate
        c = counter[0]
        left = pad(list(vec), c) + [1]           # (vec, 1), width c+1
        right = [0] * c + [-1 % P]               # (0..0, -1), width c+1
        counter[0] = c + 1
        walk(n.left, left)
        walk(n.right, right)

    walk(node, [1])
    width = counter[0]
    rows = [[x % P for x in pad(r, width)] for r in rows]
    return LsssMatrix(rows=rows, rho=rho, cols=width)


# ===========================================================================
# Modular linear algebra over Z_P
# ===========================================================================
def _inv(a: int) -> int:
    return pow(a % P, -1, P)


def reconstruction_coefficients(
    lsss: LsssMatrix, attributes: Sequence[str]
) -> Optional[Dict[int, int]]:
    """Return ``{row_index: omega_i}`` such that ``sum omega_i * M_i = (1,0,..,0)``
    using only rows whose attribute is in ``attributes`` -- i.e. proof that the
    set satisfies the policy.  Returns ``None`` if the set does not satisfy it.

    We solve ``M_S^T @ omega = e_1`` over Z_P, where ``M_S`` are the candidate
    rows, via Gaussian elimination.  The target vector is ``e_1 = (1,0,...,0)``.
    """
    candidate = lsss.satisfying_rows(attributes)
    if not candidate:
        return None

    cols = lsss.cols
    # Build augmented system A x = b where columns of A are the candidate rows,
    # so A has shape (cols, len(candidate)); we want a combination of rows.
    # Equivalent: find x with sum_k x_k * row_k == e_1.
    n = len(candidate)
    # Matrix of shape cols x n (each column is a candidate row vector)
    A = [[lsss.rows[candidate[k]][j] % P for k in range(n)] for j in range(cols)]
    b = [1] + [0] * (cols - 1)

    # Gaussian elimination on the (cols x n) system for x (length n).
    aug = [A[r][:] + [b[r]] for r in range(cols)]
    pivot_col_of_row: List[int] = []
    row = 0
    for col in range(n):
        # find pivot
        piv = None
        for r in range(row, cols):
            if aug[r][col] % P != 0:
                piv = r
                break
        if piv is None:
            continue
        aug[row], aug[piv] = aug[piv], aug[row]
        inv = _inv(aug[row][col])
        aug[row] = [(v * inv) % P for v in aug[row]]
        for r in range(cols):
            if r != row and aug[r][col] % P != 0:
                factor = aug[r][col]
                aug[r] = [(aug[r][j] - factor * aug[row][j]) % P
                          for j in range(n + 1)]
        pivot_col_of_row.append(col)
        row += 1
        if row == cols:
            break

    # Check consistency: any all-zero coefficient row with non-zero rhs -> no soln
    for r in range(cols):
        if all(aug[r][j] % P == 0 for j in range(n)) and aug[r][n] % P != 0:
            return None

    x = [0] * n
    for r, col in enumerate(pivot_col_of_row):
        x[col] = aug[r][n] % P

    # Verify the solution actually reconstructs e_1 (guards against free vars).
    check = [0] * cols
    for k in range(n):
        if x[k] == 0:
            continue
        for j in range(cols):
            check[j] = (check[j] + x[k] * lsss.rows[candidate[k]][j]) % P
    if check != [1 % P] + [0] * (cols - 1):
        return None

    return {candidate[k]: x[k] for k in range(n) if x[k] != 0}


def satisfies(lsss: LsssMatrix, attributes: Sequence[str]) -> bool:
    return reconstruction_coefficients(lsss, attributes) is not None
