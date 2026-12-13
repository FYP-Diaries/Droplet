// Should this field show, given the other values? (the definition's show_if)
export function isVisible(field, config, fields) {
  if (!field.show_if) return true
  let current = config[field.show_if.field]
  if (current === undefined) current = fields.find((f) => f.key === field.show_if.field)?.default
  return field.show_if.equals.includes(current)
}