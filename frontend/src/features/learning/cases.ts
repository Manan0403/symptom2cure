export interface ExpectedRubric {
  /** Row in the loaded Kent data. Picks are compared by path, because ids can change when the data is loaded again. */
  rubricId: number
  path: string
  reason: string
}

export interface LearningCase {
  id: string
  title: string
  story: string[]
  expected: ExpectedRubric[]
}

export const REVIEW_LABEL = 'Sample answer, awaiting doctor review'

/** The guided case asks for these two rubrics in this order. */
export const GUIDED_CASE: LearningCase = {
  id: 'guided-itchy-skin',
  title: 'Itchy skin at night',
  story: [
    'Ravi, 45, is a made-up patient. The skin of his arms and back has itched for three weeks.',
    'The itching is worst at night. It also starts whenever he gets warm, for example under a thick blanket or in a heated room.',
  ],
  expected: [
    {
      rubricId: 288000,
      path: 'SKIN > ITCHING > night',
      reason: 'Ravi says that the itching is worst at night, so the time of day narrows the general entry for itching.',
    },
    {
      rubricId: 288060,
      path: 'SKIN > ITCHING > warm, on becoming',
      reason: 'The itching starts whenever he gets warm. What brings a symptom on is as useful as the symptom itself.',
    },
  ],
}
