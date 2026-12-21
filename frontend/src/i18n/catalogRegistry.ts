import sharedPT from './shared.pt-BR.json'
import sharedEN from './shared.en-US.json'
import homePT from './home.pt-BR.json'
import homeEN from './home.en-US.json'
import authPT from './auth.pt-BR.json'
import authEN from './auth.en-US.json'
import adminPT from './admin.pt-BR.json'
import adminEN from './admin.en-US.json'

export const ptBR = { ...sharedPT, ...homePT, ...authPT, ...adminPT }
export const enUS: Record<keyof typeof ptBR, string> = { ...sharedEN, ...homeEN, ...authEN, ...adminEN }
