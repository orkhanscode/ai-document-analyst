export const demoMode = import.meta.env.DEV && import.meta.env.VITE_DEMO_MODE === 'true' && ['localhost', '127.0.0.1', '[::1]'].includes(window.location.hostname)

function requireEnv(name: string): string {
  const value: unknown = import.meta.env[name]
  if (typeof value !== 'string' || !value.trim()) {
    throw new Error(`Missing required environment variable: ${name}`)
  }
  return value.trim()
}

export const env = {
  apiBaseUrl: (demoMode ? '' : requireEnv('VITE_API_BASE_URL')).replace(/\/$/, ''),
  supabaseUrl: demoMode ? '' : requireEnv('VITE_SUPABASE_URL'),
  supabaseAnonKey: demoMode ? '' : requireEnv('VITE_SUPABASE_ANON_KEY'),
}
