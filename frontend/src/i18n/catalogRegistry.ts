import sharedPT from './shared.pt-BR.json'
import sharedEN from './shared.en-US.json'
import homePT from './home.pt-BR.json'
import homeEN from './home.en-US.json'
import authPT from './auth.pt-BR.json'
import authEN from './auth.en-US.json'
import adminPT from './admin.pt-BR.json'
import adminEN from './admin.en-US.json'
import panelPT from './panel.pt-BR.json'
import panelEN from './panel.en-US.json'
import avatarPT from './avatar.pt-BR.json'
import avatarEN from './avatar.en-US.json'
import reportsPT from './reports.pt-BR.json'
import reportsEN from './reports.en-US.json'

export const ptBR = { ...sharedPT, ...homePT, ...authPT, ...adminPT, ...panelPT, ...avatarPT, ...reportsPT }
export const enUS: Record<keyof typeof ptBR, string> = { ...sharedEN, ...homeEN, ...authEN, ...adminEN, ...panelEN, ...avatarEN, ...reportsEN }
