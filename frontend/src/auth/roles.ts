/** What a person's roles open in the shell (roadmap FC6b steps 0 and 1). */

/** The office's settings: its administrator and its gestor de configuração. */
export const configures = (roles: string[]) => roles.includes('tenant_admin') || roles.includes('settings_admin')

/** The office's work (cases, tasks, the office view): every role but the gestor de configuração, and a member with
 * no role yet, who is shown the way to their other offices there. */
export const seesWork = (roles: string[]) => roles.length === 0 || roles.some(role => role !== 'settings_admin')

/** Who assigns tasks and may read the whole team's queue (roadmap MR0): the office's administrator or a project's. */
export const manages = (roles: string[]) => roles.includes('tenant_admin') || roles.includes('project_admin')

/** The health of a project: who can act on what stops it. */
export const seesHealth = (roles: string[]) => configures(roles) || roles.includes('project_admin')

/** The areas a person can start in: the office's work, its settings, and, for Kognita's operators, what the platform
 * does in this office (roadmap PH3). */
export type StartArea = '/office' | '/settings' | '/platform/office'
export function startAreas(roles: string[], operator: boolean): StartArea[] {
  const areas: (StartArea | false)[] = [seesWork(roles) && '/office', configures(roles) && '/settings', operator && '/platform/office']
  return areas.filter((area): area is StartArea => area !== false)
}

/** Where a signed-in person starts: with more than one area a choice, with one area that area. */
export function landing(roles: string[], operator = false): 'choose' | StartArea {
  const areas = startAreas(roles, operator)
  return areas.length > 1 ? 'choose' : areas[0] ?? '/office'
}
