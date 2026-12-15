// The onboarding survey (/welcome) shows once, after the first login.
// Answers live in Supabase user metadata (shared shape, demo-eve spec):
//   user.user_metadata.onboarding = { role, goals: [], apps: [], familiarity,
//                                     team_size, completed_at | null, skipped_at | null }
export const needsOnboarding = (user) => {
  const ob = user?.user_metadata?.onboarding
  return Boolean(user) && !(ob?.completed_at || ob?.skipped_at)
}

// Where to go after logging in: the survey first time, otherwise where they were headed.
export const afterLogin = (user, from) => (needsOnboarding(user) ? '/welcome' : from || '/home')