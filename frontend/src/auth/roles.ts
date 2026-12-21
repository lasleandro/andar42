/** What a person's roles open in the shell (roadmap FC6b steps 0 and 1). */

/** The office's settings: its administrator and its gestor de configuração. */
export const configures = (roles: string[]) => roles.includes('tenant_admin') || roles.includes('settings_admin')

/** The office's work (cases, tasks, the office view): every role but the gestor de configuração, and a member with
 * no role yet, who is shown the way to their other offices there. */
export const seesWork = (roles: string[]) => roles.length === 0 || roles.some(role => role !== 'settings_admin')

/** The health of a project: who can act on what stops it. */
export const seesHealth = (roles: string[]) => configures(roles) || roles.includes('project_admin')

/** Where a signed-in person starts: both areas offer a choice, one area opens directly. */
export function landing(roles: string[]): 'choose' | '/settings' | '/office' {
  if (configures(roles) && seesWork(roles)) return 'choose'
  return configures(roles) ? '/settings' : '/office'
}
