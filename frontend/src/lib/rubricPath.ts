const SEPARATOR = ' > '

/**
 * Deep rubrics are often fragments that mean nothing alone ("from the"), so labels need the
 * parent too. Chapters are never used as the parent; screens show those separately.
 */
export function rubricLabel(rubric: { name: string; path?: string }): { parent: string; leaf: string } {
  const parts = rubric.path ? rubric.path.split(SEPARATOR) : [rubric.name]
  return { parent: parts.length > 2 ? parts[parts.length - 2] : '', leaf: rubric.name }
}
