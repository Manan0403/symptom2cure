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

export const PRACTICE_CASES: LearningCase[] = [
  {
    id: 'headache',
    title: 'Headache that stops her work',
    story: [
      'Meera, 28, is a made-up patient. She gets a headache two or three times a month, and she points to both temples.',
      'Bright light brings it on, so she draws the curtains. The noise of traffic makes it worse, and so does bending down to pick something up.',
      'When it is bad she has to stop work and lie down. Between headaches she is well.',
    ],
    expected: [
      { rubricId: 253586, path: 'HEAD > PAIN, headache in general > Temples', reason: 'Meera points to both temples, so the place of the pain has its own rubric.' },
      { rubricId: 252500, path: 'HEAD > PAIN, headache in general > light, in general, from', reason: 'Bright light brings the headache on. The word “from” in a rubric names a trigger.' },
      { rubricId: 252570, path: 'HEAD > PAIN, headache in general > noise, from', reason: 'Traffic noise makes the headache worse. Light and noise are separate triggers, so each has its own rubric.' },
      { rubricId: 252717, path: 'HEAD > PAIN, headache in general > stooping, from', reason: 'Bending down makes the headache worse. Kent files this under the older word “stooping”.' },
      { rubricId: 252495, path: 'HEAD > PAIN, headache in general > lie down, must', reason: 'She has to stop and lie down. This describes what the pain makes her do, not whether lying down helps.' },
    ],
  },
  {
    id: 'dry-cough',
    title: 'Dry cough at night',
    story: [
      'Imran, 34, is a made-up patient. He has had a cough for ten days, since a cold. Nothing comes up when he coughs.',
      'He hardly coughs in the day. At night the cough is dry and keeps him awake, and lying down makes it worse.',
      'He feels a constant tickle in the larynx, the voice box, just before each bout. Talking for long also starts the cough.',
    ],
    expected: [
      { rubricId: 270347, path: 'COUGH > DRY > night', reason: 'Nothing comes up, so the cough is dry, and it troubles him at night. This one rubric holds both facts.' },
      { rubricId: 270739, path: 'COUGH > LYING agg. > night', reason: 'Lying down at night makes the cough worse. “agg.” is short for aggravation, which means made worse.' },
      { rubricId: 271281, path: 'COUGH > TICKLING > larynx, in, from', reason: 'A tickle in the larynx comes just before each bout. The sub-rubric names the place where he feels it.' },
      { rubricId: 271238, path: 'COUGH > TALKING', reason: 'Talking for long starts the cough, so it is a trigger with its own rubric.' },
    ],
  },
  {
    id: 'indigestion',
    title: 'Indigestion after meals',
    story: [
      'Farah, 41, is a made-up patient. For two months her stomach has felt too full after meals, even when she eats a normal amount.',
      'After eating she also gets a burning feeling that rises from the stomach behind the breastbone.',
      'Her stomach swells, and the swelling eases when she belches. Rich food makes her belch far more than plain food.',
    ],
    expected: [
      { rubricId: 262646, path: 'STOMACH > FULLNESS, sensation of > eating, after', reason: 'Her stomach feels too full after meals. The rubric joins the feeling with the time it comes.' },
      { rubricId: 262709, path: 'STOMACH > HEARTBURN > eating, after', reason: 'A burning feeling that rises behind the breastbone is heartburn, and hers comes after eating.' },
      { rubricId: 262110, path: 'STOMACH > DISTENTION > eructations amel.', reason: 'The swelling eases when she belches. Kent calls belching “eructations”, and “amel.” is short for amelioration, which means made better.' },
      { rubricId: 262284, path: 'STOMACH > ERUCTATIONS > rich food, after', reason: 'Rich food makes her belch more, so the belching has its own trigger. This is separate from the relief that belching brings.' },
    ],
  },
]
