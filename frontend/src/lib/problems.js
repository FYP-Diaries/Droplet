// Turns the backend's problem list into calm, plain to-dos.
// A step you just dragged in always starts unwired with empty fields. Those
// are "setup" problems: normal, expected, and shown as a to-do, not an error.
// Anything else (a wrong value, a missing trigger) stays a "Fix".

export const isSetupProblem = (p) =>
  p.code === 'orphan' || (p.code === 'field' && /This is required\.?$/.test(p.message ?? ''))

// "A, B and C"
const listInWords = (words) => (words.length < 2 ? words.join('') : `${words.slice(0, -1).join(', ')} and ${words.at(-1)}`)

// For one step's problems: { todos: ["Connect it…", "Fill in Folder and File name"], fixes: [problem] }
// fieldLabel(key) gives a field's label from the step's form.
export function sortStepProblems(problems, fieldLabel) {
  const todos = []
  const fixes = []
  const missing = []
  for (const p of problems) {
    if (p.code === 'orphan') todos.push('Connect a wire into it from an earlier step.')
    else if (isSetupProblem(p)) missing.push(fieldLabel(p.field) ?? p.field)
    else fixes.push(p)
  }
  if (missing.length) todos.push(`Fill in ${listInWords(missing)}.`)
  return { todos, fixes }
}