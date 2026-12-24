"""Rank remedies on evidence from one or several repertories (plan §4).

Sums use exact fractions, not floats: thirds would otherwise make equal scores differ in the last
digit and change the order of tied remedies.
"""

from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
from typing import Dict, List, Protocol, Sequence

from ..schemas.analysis import AnalysisRequest


class AnalysisRepository(Protocol):
    def grade_maximums(self, codes: Sequence[str]) -> Dict[str, int]: ...
    def expand_rubrics(self, rubric_ids: Sequence[int], codes: Sequence[str], follow_links: bool) -> List[dict]: ...
    def evidence(self, rubric_ids: Sequence[int]) -> List[dict]: ...


class UnknownRepertory(ValueError):
    pass


class RubricNotAvailable(ValueError):
    pass


def _exact(value: float) -> Fraction:
    return Fraction(str(value))


def analyse(repository: AnalysisRepository, request: AnalysisRequest) -> dict:
    combined = request.mode == "combined"
    grade_max = repository.grade_maximums(request.repertories)
    missing_books = [code for code in request.repertories if code not in grade_max]
    if missing_books:
        raise UnknownRepertory(f"Repertory not found: {', '.join(missing_books)}.")

    # The rubrics that count as evidence for each chosen rubric, by book.
    sources: Dict[int, List[dict]] = defaultdict(list)
    for row in repository.expand_rubrics([r.rubric_id for r in request.rubrics], request.repertories, combined):
        sources[row["basket_id"]].append(row)
    unavailable = [r.rubric_id for r in request.rubrics
                   if not any(row["rubric_id"] == r.rubric_id for row in sources[r.rubric_id])]
    if unavailable:
        raise RubricNotAvailable(
            f"Not in the chosen repertories: rubric {', '.join(str(rubric_id) for rubric_id in unavailable)}.")

    bonus = _exact(request.agreement_bonus) if combined else Fraction(0)
    book_weight = {code: _exact(request.repertory_weights.get(code, 1)) for code in request.repertories}

    def strength(code: str, grade: int) -> Fraction:
        points = (Fraction(grade, grade_max[code]) if combined
                  else _exact(request.grade_weights.get(grade, grade)))
        return book_weight[code] * points

    def evidence_for(rubric_id: int, grades: Dict[int, int]) -> Dict[str, dict]:
        """The highest grade in each book. The chosen rubric itself wins a tie with its equivalents."""
        best: Dict[str, dict] = {}
        for row in sorted(sources[rubric_id], key=lambda row: row["rubric_id"] != rubric_id):
            code, grade = row["repertory"], grades.get(row["rubric_id"], 0)
            if grade > (best[code]["grade"] if code in best else 0):
                best[code] = {"rubric_id": row["rubric_id"], "grade": grade, "grade_max": grade_max[code]}
        return best

    ranked = []
    all_ids = sorted({row["rubric_id"] for rows in sources.values() for row in rows})
    for order, remedy in enumerate(repository.evidence(all_ids)):
        score, agreement, per_rubric, covered = Fraction(0), 0, [], set()
        for rubric in request.rubrics:
            evidence = evidence_for(rubric.rubric_id, remedy["grades"])
            if not evidence:
                continue
            base = max(strength(code, item["grade"]) for code, item in evidence.items())
            total = base + bonus * (len(evidence) - 1)
            score += rubric.importance * total
            agreement += len(evidence)
            covered.add(rubric.rubric_id)
            per_rubric.append({"rubric_id": rubric.rubric_id, "evidence": evidence,
                               "base": float(base), "agree": len(evidence), "s": float(total)})
        if any(rubric.eliminative and rubric.rubric_id not in covered for rubric in request.rubrics):
            continue
        position = (-len(covered), -score, order) if request.sort == "coverage_then_score" else (-score, -len(covered), order)
        ranked.append((position, {
            "remedy": {"remedy_id": remedy["remedy_id"], "abbrev": remedy["abbrev"], "full_name": remedy["full_name"]},
            "coverage": len(covered), "coverage_total": len(request.rubrics), "score": float(score),
            "agreement_avg": agreement / len(request.rubrics), "per_rubric": per_rubric, "has_mm": remedy["has_mm"],
        }))
    ranked.sort(key=lambda item: item[0])

    basket = {rubric.rubric_id for rubric in request.rubrics}
    rubrics, overlaps = [], []
    for rubric in request.rubrics:
        rows = sources[rubric.rubric_id]
        own = next(row for row in rows if row["rubric_id"] == rubric.rubric_id)
        equivalents = [{key: row[key] for key in ("rubric_id", "repertory", "path")} for row in rows if row is not own]
        rubrics.append({"rubric_id": rubric.rubric_id, "path": own["path"], "repertory": own["repertory"],
                        "importance": rubric.importance, "eliminative": rubric.eliminative, "equivalents": equivalents})
        overlaps += [[rubric.rubric_id, row["rubric_id"]] for row in equivalents
                     if row["rubric_id"] in basket and rubric.rubric_id < row["rubric_id"]]
    return {
        "mode": request.mode, "repertories": request.repertories, "sort": request.sort,
        "repertory_weights": {code: float(weight) for code, weight in book_weight.items()},
        "agreement_bonus": float(bonus), "rubrics": rubrics,
        # Pairs of chosen rubrics that are the same symptom in two books, so it counts twice.
        "overlaps": overlaps,
        "remedies": [result for _, result in ranked],
    }
