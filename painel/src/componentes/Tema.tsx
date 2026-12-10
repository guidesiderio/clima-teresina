import { useState } from 'react'

type Tema = 'claro' | 'escuro' | 'sistema'

function lerTema(): Tema {
  try {
    const t = localStorage.getItem('tema')
    return t === 'claro' || t === 'escuro' ? t : 'sistema'
  } catch {
    return 'sistema'
  }
}

/** Alterna claro → escuro → sistema, guardando a escolha no navegador. */
export function BotaoTema() {
  const [tema, setTema] = useState<Tema>(lerTema)
  const proximo: Record<Tema, Tema> = { sistema: 'claro', claro: 'escuro', escuro: 'sistema' }
  const rotulos: Record<Tema, string> = { sistema: 'tema do sistema', claro: 'tema claro', escuro: 'tema escuro' }

  function trocar() {
    const novo = proximo[tema]
    setTema(novo)
    if (novo === 'sistema') delete document.documentElement.dataset.tema
    else document.documentElement.dataset.tema = novo
    try {
      if (novo === 'sistema') localStorage.removeItem('tema')
      else localStorage.setItem('tema', novo)
    } catch {
      /* navegação privada: a escolha vale só para esta visita */
    }
  }

  return (
    <button type="button" className="botao-tema mono" onClick={trocar} aria-label={`Trocar tema (atual: ${rotulos[tema]})`}>
      <span aria-hidden="true">{tema === 'claro' ? '☀' : tema === 'escuro' ? '☾' : '◐'}</span> {rotulos[tema]}
    </button>
  )
}
