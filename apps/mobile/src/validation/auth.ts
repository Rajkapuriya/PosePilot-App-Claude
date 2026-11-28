/**
 * Client-side validation mirroring backend rules (backend/app/schemas/auth.py).
 * Messages are i18n keys, translated at render time.
 */
import { z } from 'zod';

export const PASSWORD_MIN = 10;
export const PASSWORD_MAX = 128;

export const emailSchema = z.email({ error: 'validation.emailInvalid' }).max(320);

export const newPasswordSchema = z
  .string()
  .min(PASSWORD_MIN, { error: 'validation.passwordShort' })
  .max(PASSWORD_MAX)
  .refine((v) => v.trim() === v, { error: 'validation.passwordWhitespace' })
  .refine((v) => /\p{L}/u.test(v) && /[^\p{L}]/u.test(v), { error: 'validation.passwordWeak' });

export const loginSchema = z.object({
  email: emailSchema,
  password: z.string().min(1, { error: 'validation.required' }).max(PASSWORD_MAX),
});

export const registerSchema = z.object({
  email: emailSchema,
  password: newPasswordSchema,
  confirmOver18: z.boolean().refine((v) => v, { error: 'validation.over18Required' }),
});

export const forgotSchema = z.object({ email: emailSchema });

export const resetSchema = z.object({ newPassword: newPasswordSchema });

export type LoginForm = z.infer<typeof loginSchema>;
export type RegisterForm = z.infer<typeof registerSchema>;
export type ForgotForm = z.infer<typeof forgotSchema>;
export type ResetForm = z.infer<typeof resetSchema>;
