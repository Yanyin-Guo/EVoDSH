"""Explicit interventions, not causal claims inferred from trace correlations."""
from __future__ import annotations


class DependencyGraph:
    def __init__(self, dependencies: dict[str,list[str]]):
        self.dependencies = dependencies

    def closure(self, module: str) -> list[str]:
        done, active = set(), set()
        def visit(node):
            if node in active:
                raise ValueError(f'cyclic module dependency at {node}')
            if node in done:
                return
            if node not in self.dependencies:
                raise ValueError(f'unknown module dependency: {node}')
            active.add(node)
            for dep in self.dependencies[node]:
                visit(dep)
            active.remove(node); done.add(node)
        visit(module)
        return sorted(done)


def intervention(base: float, single_i: float, single_j: float | None = None, joint: float | None = None) -> dict:
    if (single_j is None) != (joint is None):
        raise ValueError('both single_j and joint are required for interaction')
    return {'delta_i':single_i-base, 'delta_j':None if single_j is None else single_j-base,
            'interaction':None if joint is None else joint-single_i-single_j+base}
