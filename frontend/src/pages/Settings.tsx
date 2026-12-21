import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Save } from 'lucide-react'
import { errorMessage } from '../api/client'
import { fetchSettings, saveSettings } from '../api/endpoints'
import type { Settings as SettingsModel } from '../api/types'
import { useToast } from '../components/Toast'
import { Field, Spinner } from '../components/ui'

export function Settings() {
  const toast = useToast()
  const queryClient = useQueryClient()
  const { data, isLoading, isError, error } = useQuery({ queryKey: ['settings'], queryFn: fetchSettings })
  const [form, setForm] = useState<SettingsModel | null>(null)

  useEffect(() => {
    if (data) setForm(data)
  }, [data])

  const save = useMutation({
    mutationFn: (s: SettingsModel) => saveSettings(s),
    onSuccess: (saved) => {
      toast.success('Configurações salvas. O motor as aplicará em até 1 minuto.')
      queryClient.setQueryData(['settings'], saved)
    },
    onError: (e) => toast.error(errorMessage(e)),
  })

  if (isLoading || !form) return isError ? <div className="form-error">{errorMessage(error)}</div> : <Spinner />

  const text = (key: keyof SettingsModel) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [key]: e.target.value })
  const num = (key: keyof SettingsModel) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [key]: Number(e.target.value) })

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Configurações</h1>
          <p>O motor de processamento baixa estas configurações automaticamente (versão atual: {form.version}).</p>
        </div>
        <button className="btn btn-accent" disabled={save.isPending} onClick={() => save.mutate(form)}>
          <Save size={16} /> Salvar alterações
        </button>
      </div>

      <div className="grid">
        <div className="card">
          <div className="section-title">Pastas</div>
          <p className="muted" style={{ marginTop: -4 }}>
            Caminhos relativos ficam dentro da raiz de dados do motor. Use caminho absoluto para a pasta do scanner em rede (ex.: <code>\\servidor\scans</code>).
          </p>
          <div className="form-grid">
            <Field label="Entrada (scanner)"><input type="text" value={form.inputDir} onChange={text('inputDir')} /></Field>
            <Field label="Arquivo digital"><input type="text" value={form.storageDir} onChange={text('storageDir')} /></Field>
            <Field label="Arquivo morto"><input type="text" value={form.archiveDir} onChange={text('archiveDir')} /></Field>
            <Field label="Quarentena"><input type="text" value={form.quarantineDir} onChange={text('quarantineDir')} /></Field>
            <Field label="Duplicatas"><input type="text" value={form.duplicatesDir} onChange={text('duplicatesDir')} /></Field>
            <Field label="Relatórios"><input type="text" value={form.reportsDir} onChange={text('reportsDir')} /></Field>
          </div>
        </div>

        <div className="card">
          <div className="section-title">Reconhecimento de texto (OCR)</div>
          <div className="form-grid">
            <Field label="Idioma" hint="Código do Tesseract. Ex.: por ou por+eng"><input type="text" value={form.ocrLanguage} onChange={text('ocrLanguage')} /></Field>
            <Field label="Resolução (DPI)" hint="300 é o recomendado."><input type="number" value={form.ocrDpi} onChange={num('ocrDpi')} /></Field>
            <Field label="Páginas lidas por documento" hint="Só as primeiras páginas são usadas para classificar."><input type="number" value={form.ocrMaxPages} onChange={num('ocrMaxPages')} /></Field>
            <Field label="Mínimo de caracteres" hint="Abaixo disso, o texto é considerado ilegível."><input type="number" value={form.minTextChars} onChange={num('minTextChars')} /></Field>
          </div>
        </div>

        <div className="card">
          <div className="section-title">Processamento</div>
          <div className="form-grid">
            <Field label="Processamentos simultâneos" hint="Mudança exige reiniciar o motor."><input type="number" value={form.workers} onChange={num('workers')} /></Field>
            <Field label="Varredura da entrada (min)" hint="Rede de segurança para pastas de rede."><input type="number" value={form.rescanMinutes} onChange={num('rescanMinutes')} /></Field>
            <Field label="Tamanho mínimo do PDF (bytes)"><input type="number" value={form.minFileBytes} onChange={num('minFileBytes')} /></Field>
            <Field label="Palavras no título do arquivo"><input type="number" value={form.titleWords} onChange={num('titleWords')} /></Field>
          </div>
        </div>

        <div className="card">
          <div className="section-title">Retenção, relatórios e alertas</div>
          <div className="form-grid">
            <Field label="Arquivar após (dias)" hint="Documentos mais antigos vão para o arquivo morto."><input type="number" value={form.retentionDays} onChange={num('retentionDays')} /></Field>
            <Field label="Hora do arquivamento (0–23)"><input type="number" min={0} max={23} value={form.cleanupHour} onChange={num('cleanupHour')} /></Field>
            <Field label="Hora do relatório diário (0–23)"><input type="number" min={0} max={23} value={form.reportHour} onChange={num('reportHour')} /></Field>
            <Field label="Alerta de disco (GB livres)" hint="Abaixo disso o processamento pausa."><input type="number" step="0.5" value={form.diskAlertGb} onChange={num('diskAlertGb')} /></Field>
          </div>
        </div>
      </div>
    </>
  )
}
