"""
Templates HTML para as rotas que retornam páginas web.
"""


def html_fila(pacientes: list[dict]) -> str:
    """Gera a página HTML da fila de triagem."""

    COR = {
        "vermelho": ("#ff4d4f", "#fff1f0", "🔴"),
        "amarelo":  ("#faad14", "#fffbe6", "🟡"),
        "verde":    ("#52c41a", "#f6ffed", "🟢"),
    }

    def badge(prioridade):
        cor, bg, emoji = COR.get(prioridade, ("#999", "#f9f9f9", "⚪"))
        return (
            f'<span style="background:{bg};color:{cor};border:1px solid {cor};'
            f'padding:2px 10px;border-radius:12px;font-weight:600;font-size:0.85em;">'
            f'{emoji} {prioridade.upper()}</span>'
        )

    linhas_html = ""
    if not pacientes:
        linhas_html = (
            '<tr><td colspan="5" style="text-align:center;color:#999;padding:32px;">'
            'Fila vazia — nenhum paciente aguardando</td></tr>'
        )
    else:
        for i, p in enumerate(pacientes, 1):
            _, bg, _ = COR.get(p["prioridade"], ("#999", "#fff", "⚪"))
            linhas_html += f"""
            <tr style="background:{bg if i % 2 == 0 else '#fff'}">
                <td style="font-weight:700;color:#555;">{i}º</td>
                <td>#{p['id']} — <strong>{p['nome']}</strong></td>
                <td>{p['sintoma']}</td>
                <td>{badge(p['prioridade'])}</td>
                <td style="color:#777;font-size:0.9em;">{p['horaChegada']}</td>
            </tr>"""

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Fila de Triagem — Pronto-Socorro</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: 'Segoe UI', Arial, sans-serif;
      background: #f0f2f5;
      color: #222;
      padding: 24px 16px;
    }}
    .card {{
      max-width: 900px;
      margin: 0 auto;
      background: #fff;
      border-radius: 16px;
      box-shadow: 0 4px 24px rgba(0,0,0,0.08);
      overflow: hidden;
    }}
    header {{
      background: linear-gradient(135deg, #003f8f, #0066cc);
      color: #fff;
      padding: 24px 32px;
    }}
    header h1 {{ font-size: 1.6rem; margin-bottom: 4px; }}
    header p  {{ opacity: 0.8; font-size: 0.9rem; }}
    .badge-count {{
      display: inline-block;
      background: rgba(255,255,255,0.2);
      border-radius: 8px;
      padding: 2px 12px;
      font-size: 0.85rem;
      margin-top: 10px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
    }}
    th {{
      background: #fafafa;
      border-bottom: 2px solid #e8e8e8;
      padding: 12px 16px;
      text-align: left;
      font-size: 0.8rem;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: #666;
    }}
    td {{
      padding: 13px 16px;
      border-bottom: 1px solid #f0f0f0;
      font-size: 0.95rem;
    }}
    tr:last-child td {{ border-bottom: none; }}
    footer {{
      padding: 14px 24px;
      background: #fafafa;
      border-top: 1px solid #eee;
      font-size: 0.8rem;
      color: #999;
      text-align: right;
    }}
  </style>
</head>
<body>
  <div class="card">
    <header>
      <h1>Fila de Triagem — Pronto-Socorro</h1>
      <p>Pacientes ordenados por prioridade (vermelho &gt; amarelo &gt; verde) e hora de chegada</p>
      <span class="badge-count">{len(pacientes)} paciente(s) aguardando</span>
    </header>
    <table>
      <thead>
        <tr>
          <th>Posição</th>
          <th>Paciente</th>
          <th>Sintoma</th>
          <th>Prioridade</th>
          <th>Chegada</th>
        </tr>
      </thead>
      <tbody>
        {linhas_html}
      </tbody>
    </table>
    <footer>Atualizado em: {__import__('datetime').datetime.now().strftime('%d/%m/%Y %H:%M:%S')} — Servidor Triagem SD/IFSul</footer>
  </div>
</body>
</html>"""
