import type { SelectedRubric } from '../../lib/api/client'

export function addPick(picks: SelectedRubric[], rubric: SelectedRubric): SelectedRubric[] {
  if (picks.some((row) => row.rubric_id === rubric.rubric_id)) return picks
  return [...picks, { rubric_id: rubric.rubric_id, name: rubric.name, path: rubric.path }]
}

export function removePick(picks: SelectedRubric[], rubricId: number): SelectedRubric[] {
  return picks.filter((row) => row.rubric_id !== rubricId)
}
