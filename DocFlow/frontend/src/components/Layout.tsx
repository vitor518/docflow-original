import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Bell, FileText, KeyRound, LayoutDashboard, LogOut, ScrollText, Settings as SettingsIcon, Tags, Users } from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { fetchAlerts, fetchEngineStatus } from '../api/endpoints'
import { roleLabel } from '../lib/format'
import { ChangePasswordModal } from './ChangePasswordModal'
import { AlertsModal } from './AlertsModal'

export function Layout() {
  const { user, logout, hasRole } = useAuth()
  const [showPassword, setShowPassword] = useState(false)
  const [showAlerts, setShowAlerts] = useState(false)

  const engine = useQuery({ queryKey: ['engine'], queryFn: fetchEngineStatus, refetchInterval: 15_000 })
  const alerts = useQuery({ queryKey: ['alerts'], queryFn: fetchAlerts, refetchInterval: 30_000 })
  const unread = alerts.data?.filter((a) => !a.read).length ?? 0

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-logo">
            <img src="/logo.png" alt="" />
          </div>
          <div>
            <div className="brand-name">DocFlow</div>
            <div className="brand-sub">Gestão de documentos</div>
          </div>
        </div>

        <div className="nav-label">NAVEGAÇÃO</div>
        <nav className="nav">
          <NavLink to="/" end>
            <LayoutDashboard size={18} /> Dashboard
          </NavLink>
          <NavLink to="/documents">
            <FileText size={18} /> Documentos
          </NavLink>
          <NavLink to="/categories">
            <Tags size={18} /> Categorias
          </NavLink>
          {hasRole('ADMIN') && (
            <>
              <NavLink to="/settings">
                <SettingsIcon size={18} /> Configurações
              </NavLink>
              <NavLink to="/users">
                <Users size={18} /> Usuários
              </NavLink>
              <NavLink to="/audit">
                <ScrollText size={18} /> Auditoria
              </NavLink>
            </>
          )}
        </nav>

        <div className="sidebar-footer">
          <div className="user-box">
            <div className="avatar">{user?.fullName.charAt(0).toUpperCase()}</div>
            <div>
              <div className="user-name">{user?.fullName}</div>
              <div className="user-role">{user && roleLabel[user.role]}</div>
            </div>
          </div>
          <button className="side-btn" onClick={() => setShowPassword(true)}>
            <KeyRound size={16} /> Alterar senha
          </button>
          <button className="side-btn" onClick={logout}>
            <LogOut size={16} /> Sair
          </button>
        </div>
      </aside>

      <div className="main">
        <header className="topbar">
          <div className="flex">
            <span className={`dot ${engine.data ? (engine.data.online ? 'on' : 'off') : ''}`} />
            <strong>{engine.data ? (engine.data.online ? 'Motor online' : 'Motor offline') : 'Verificando motor...'}</strong>
          </div>
          <div className="topbar-actions">
            <button className="btn btn-ghost btn-sm" onClick={() => setShowAlerts(true)} aria-label="Alertas">
              <Bell size={16} /> Alertas
              {unread > 0 && <span className="badge badge-bad">{unread}</span>}
            </button>
          </div>
        </header>
        <main className="content">
          <Outlet />
        </main>
      </div>

      {showPassword && <ChangePasswordModal onClose={() => setShowPassword(false)} />}
      {showAlerts && <AlertsModal onClose={() => setShowAlerts(false)} />}
    </div>
  )
}
