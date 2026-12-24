import type { OfficeWords } from '../words/words'

/** The founder customer's words as `/api/v1/words` answers them in pt-BR (project 2 of the test servers), from its
 * template's `vocabulary.yaml` and the platform's capability words. */
/** The founder customer's words, for the project of id `projectId`. */
export const founderWords = (projectId: number): OfficeWords => ({ ...FOUNDER_WORDS, projects: { [String(projectId)]: FOUNDER_WORDS.projects['2'] } })

export const FOUNDER_WORDS: OfficeWords = {
  projects: {
    '2': {
      functions: { controladoria: 'Controladoria', conflitos: 'Conflitos', redacao: 'Redação' },
      decisions: {
        existing: 'Caso existente', new: 'Caso novo', discard: 'Descartar', cleared: 'Sem conflito', blocked: 'Conflito: bloquear',
        retry: 'Tentar de novo', done: 'Concluir', confirmed: 'Confirmar prazos', ready: 'Minuta pronta', approved: 'Aprovar e enviar',
        changes: 'Pedir ajustes', denied: 'Não enviar', sent_by_hand: 'Foi enviado à mão', not_sent: 'Não foi enviado',
      },
      capabilities: { 'drive.file_case': 'arquivar no Drive', 'draft.prepare': 'preparar a minuta' },
      nouns: { draft: 'minuta' },
    },
  },
  capabilities: { 'drive.file_case': 'arquivar no Drive', 'object.create': 'criar um registro' },
}
