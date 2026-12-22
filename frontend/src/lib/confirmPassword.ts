/** Shared confirm-password validation for register / reset flows. */

export function passwordsMatch(password: string, confirm: string): boolean {
  return confirm.length > 0 && password === confirm;
}

export function confirmPasswordError(
  password: string,
  confirm: string,
  messages: { required: string; mismatch: string },
): string | null {
  if (!confirm) return messages.required;
  if (password !== confirm) return messages.mismatch;
  return null;
}
