import { useEffect, useRef, useState } from 'react'
import type { Prescription } from '../types'
import { Confirm, ErrorText, inputClass, primaryButton, secondaryButton } from './clinicParts'
import { emptyItem, hasContent, LIMITS, type Draft, type DraftItem } from './draft'
import RemedySearch from './RemedySearch'

const TYPED_FIELDS = [
  { name: 'potency', label: 'Potency', missing: 'Enter the potency.' },
  { name: 'dose', label: 'Dose', missing: 'Enter the dose.' },
  { name: 'duration', label: 'Duration', missing: 'Enter the duration.' },
] as const

function findErrors(draft: Draft) {
  const errors: Record<string, string> = {}
  for (const item of draft.items) {
    if (item.remedyId === null) errors[`${item.key}-remedy`] = 'Choose a remedy from the list.'
    for (const field of TYPED_FIELDS) if (!item[field.name].trim()) errors[`${item.key}-${field.name}`] = field.missing
  }
  if (draft.advice.trim().split('\n').length > LIMITS.adviceLines) errors.advice = `Keep the advice to ${LIMITS.adviceLines} lines so that it prints on one page.`
  return errors
}

const sameContent = (draft: Draft, row: Prescription) => {
  const content = (items: Array<Omit<DraftItem, 'key'>>, advice: string) =>
    JSON.stringify([items.map((item) => [item.remedyId, item.potency.trim(), item.dose.trim(), item.duration.trim()]), advice.trim()])
  return content(draft.items, draft.advice) === content(row.items, row.advice)
}

interface PrescriptionFormProps {
  draft: Draft
  /** The version being corrected, if any. */
  corrects: Prescription | undefined
  draftKept: boolean
  onChange: (draft: Draft) => void
  onSave: () => void
  onDiscard: () => void
}

export default function PrescriptionForm({ draft, corrects, draftKept, onChange, onSave, onDiscard }: PrescriptionFormProps) {
  const [checked, setChecked] = useState(false)
  const [message, setMessage] = useState('')
  const [discarding, setDiscarding] = useState(false)
  const form = useRef<HTMLElement>(null)
  const focusNext = useRef('')
  const errors = checked ? findErrors(draft) : {}

  // Adding, changing or removing a remedy replaces the control in use, so the focus is moved on.
  useEffect(() => {
    if (focusNext.current) form.current?.querySelector<HTMLElement>(`[id="${focusNext.current}"]`)?.focus()
    focusNext.current = ''
  })

  const change = (changes: Partial<Draft>) => { setMessage(''); onChange({ ...draft, ...changes }) }
  const changeItem = (key: string, changes: Partial<DraftItem>) =>
    change({ items: draft.items.map((item) => item.key === key ? { ...item, ...changes } : item) })

  const addItem = () => {
    const item = emptyItem()
    focusNext.current = `${item.key}-remedy`
    change({ items: [...draft.items, item] })
  }

  const removeItem = (key: string) => {
    const items = draft.items.filter((item) => item.key !== key)
    focusNext.current = `${items[0].key}-potency`
    change({ items })
  }

  const save = () => {
    setChecked(true)
    const [first] = Object.keys(findErrors(draft))
    if (first) {
      setMessage('Not saved. Fill in the marked fields first.')
      form.current?.querySelector<HTMLElement>(`[id="${first}"]`)?.focus()
    } else if (corrects && sameContent(draft, corrects)) {
      setMessage('Not saved. Nothing has changed from the earlier version yet.')
    } else onSave()
  }

  return (
    <section ref={form} aria-labelledby="form-heading" className="min-w-0 flex-1 [&_:is(input,textarea,button)]:scroll-my-44">
      <h2 id="form-heading" className="font-serif text-xl font-bold">{corrects ? 'Correct prescription' : 'New prescription'}</h2>
      {corrects && <p className="mt-1 text-sm text-ink-muted">Saving makes a new version. Version {corrects.version} stays on record, marked as replaced.</p>}
      <ol className="mt-3 divide-y divide-ink-border border-y border-archival">
        {draft.items.map((item, index) => (
          <li key={item.key} className="py-5">
            <fieldset className="min-w-0">
              <legend className="sr-only">Remedy {index + 1}</legend>
              {item.remedyId === null
                ? <RemedySearch id={`${item.key}-remedy`} error={errors[`${item.key}-remedy`]}
                    onChoose={(remedy) => {
                      focusNext.current = `${item.key}-potency`
                      changeItem(item.key, { remedyId: remedy.remedy_id, remedyName: remedy.full_name })
                    }} />
                : <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="min-w-0 break-words font-serif text-lg font-semibold">{item.remedyName}</p>
                    <button type="button" aria-label={`Change remedy ${item.remedyName}`} onClick={() => { focusNext.current = `${item.key}-remedy`; changeItem(item.key, { remedyId: null, remedyName: '' }) }} className={secondaryButton}>Change remedy</button>
                  </div>}
              <div className="mt-3 grid gap-3 sm:grid-cols-[1fr_2fr_1fr]">
                {TYPED_FIELDS.map((field) => {
                  const id = `${item.key}-${field.name}`
                  return (
                    <div key={field.name}>
                      <label htmlFor={id} className="text-xs font-medium text-ink-muted">{field.label}</label>
                      <input id={id} autoComplete="off" value={item[field.name]} maxLength={LIMITS[field.name]} aria-invalid={Boolean(errors[id])} aria-describedby={`${id}-error`}
                        onChange={(event) => changeItem(item.key, { [field.name]: event.target.value })} className={inputClass} />
                      <ErrorText id={`${id}-error`}>{errors[id]}</ErrorText>
                    </div>
                  )
                })}
              </div>
              {draft.items.length > 1 && <button type="button" aria-label={`Remove remedy ${index + 1}`} onClick={() => removeItem(item.key)} className={`mt-3 ${secondaryButton}`}>Remove</button>}
            </fieldset>
          </li>
        ))}
      </ol>
      {draft.items.length < LIMITS.items
        ? <button type="button" onClick={addItem} className={`mt-4 ${secondaryButton}`}>Add another remedy</button>
        : <p className="mt-4 text-sm text-ink-muted">A prescription holds up to {LIMITS.items} remedies so that it prints on one page.</p>}

      <label htmlFor="advice" className="mt-5 block text-xs font-medium text-ink-muted">Advice (optional)</label>
      <textarea id="advice" rows={3} maxLength={LIMITS.advice} value={draft.advice} aria-invalid={Boolean(errors.advice)} aria-describedby="advice-error" onChange={(event) => change({ advice: event.target.value })} className={`${inputClass} resize-y`} />
      <ErrorText id="advice-error">{errors.advice}</ErrorText>

      <p role="alert" className="mt-3 text-sm text-terracotta">{message}</p>
      {discarding ? (
        <Confirm question={<p>Discard this unfinished prescription? It cannot be brought back.</p>} confirmLabel="Discard draft" keepLabel="Keep draft"
          onConfirm={onDiscard} onKeep={() => { focusNext.current = 'discard-draft'; setDiscarding(false) }} />
      ) : (
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <button type="button" onClick={save} className={primaryButton}>{corrects ? 'Save correction' : 'Save prescription'}</button>
          {hasContent(draft) && <button id="discard-draft" type="button" onClick={() => setDiscarding(true)} className={secondaryButton}>Discard draft</button>}
        </div>
      )}
      {hasContent(draft) && (draftKept
        ? <p className="mt-3 text-xs text-ink-muted">Not saved yet. This draft is kept in this browser if you leave the page.</p>
        : <p role="alert" className="mt-3 text-sm text-terracotta">This browser could not keep your draft. Save the prescription before leaving this page.</p>)}
    </section>
  )
}
