import sharedPT from './shared.pt-BR.json'
import sharedEN from './shared.en-US.json'
import homePT from './home.pt-BR.json'
import homeEN from './home.en-US.json'

export const ptBR = { ...sharedPT, ...homePT }
export const enUS: Record<keyof typeof ptBR, string> = { ...sharedEN, ...homeEN }
