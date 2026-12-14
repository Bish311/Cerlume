import { ApiError } from '../api/client'

export const SIGN_IN_REQUIRED = 'sign_in_required'
export const SEARCH_SIGN_IN_TEXT = "You've used today's free searches. Sign in for more."
export const CHAT_SIGN_IN_TEXT = "You've used today's free chats. Sign in for more."

const QUOTA_TEXT: Record<string, string> = {
  waitlisted_quota: "You're on the waitlist. Free limits reset at midnight UTC.",
  daily_quota: "You've reached today's limit. It resets at midnight UTC.",
}

export function quotaText(code: string): string | undefined {
  return QUOTA_TEXT[code]
}

export function isSignInRequired(error: unknown): boolean {
  return error instanceof ApiError && error.code === SIGN_IN_REQUIRED
}
