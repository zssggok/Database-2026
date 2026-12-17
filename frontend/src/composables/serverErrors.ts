import type { Directive } from 'vue'
import { HttpError } from '../api/client'
let nextId = 0
// Keep server validation next to the associated native control, including array fields.
function syncErrors(form: HTMLFormElement, value: unknown) {
  form.querySelectorAll('[data-server-error]').forEach((el) => el.remove())
  form.querySelectorAll('[data-server-invalid]').forEach((el) => {
    el.removeAttribute('aria-invalid')
    el.removeAttribute('aria-describedby')
    el.removeAttribute('data-server-invalid')
  })
  if (!(value instanceof HttpError)) return
  const errors = new Map<string, string[]>()
  for (const e of value.errors) {
    const field = e.field.split(/[.[]/)[0]!
    errors.set(field, [...(errors.get(field) || []), e.message])
  }
  for (const [field, messages] of errors) {
    const control = Array.from(
      form.querySelectorAll<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>('[name]'),
    ).find((el) => el.name === field)
    if (!control) continue
    const text = document.createElement('span')
    text.id = `server-error-${++nextId}`
    text.className = 'form-error'
    text.dataset.serverError = ''
    text.setAttribute('role', 'alert')
    text.textContent = messages.join('；')
    control.setAttribute('aria-invalid', 'true')
    control.setAttribute('aria-describedby', text.id)
    control.setAttribute('data-server-invalid', '')
    const group = control.closest('fieldset') || control.closest('label') || control.parentElement
    group?.appendChild(text)
  }
}
export const vServerErrors: Directive<HTMLFormElement, unknown> = {
  mounted(form, binding) {
    syncErrors(form, binding.value)
  },
  updated(form, binding) {
    syncErrors(form, binding.value)
  },
}
