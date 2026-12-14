// Lê a resposta da IA (ou usa as regras) e aplica as conferências de negócio.
// Se a IA falhar, o documento é lido por regras e marcado para conferência.
const cfg = $('Configuração').first().json;
const pedidos = $('Preparar pedido à IA').all();

function lerResposta(r) {
  if (cfg.provedor === 'ollama') {
    if (r.error) throw new Error(r.error.message ?? 'Ollama não respondeu');
    return { doc: normalizarDocumento(JSON.parse(r.message.content)), lido_por: `Ollama (${cfg.ollama_modelo})` };
  }
  if (cfg.provedor === 'claude') {
    if (r.error) throw new Error(r.error.message ?? 'Claude não respondeu');
    if (r.stop_reason === 'refusal') throw new Error('o modelo recusou o documento');
    if (r.stop_reason === 'max_tokens') throw new Error('resposta incompleta');
    const bloco = (r.content ?? []).find((b) => b.type === 'text');
    return { doc: normalizarDocumento(JSON.parse(bloco.text)), lido_por: `Claude (${r.model})` };
  }
  return null;
}

return $input.all().map((item, i) => {
  const p = pedidos[i].json;
  let doc;
  let lido_por;
  try {
    const lido = lerResposta(item.json);
    if (lido) ({ doc, lido_por } = lido);
  } catch (e) {
    doc = extrairPorRegras(p.texto);
    doc.campos_incertos.push(`IA indisponível (${e.message}); lido por regras`);
    lido_por = 'Regras (plano B)';
  }
  if (!doc) {
    doc = extrairPorRegras(p.texto);
    lido_por = 'Regras';
  }
  if (p.erro_pdf) doc.campos_incertos.push(`não foi possível ler o PDF (${p.erro_pdf})`);
  const pendencias = [...validar(doc, cfg.fornecedores), ...alertasDoEmail(p.email.assunto, p.email.corpo)];
  const json = { email: p.email, arquivo: p.arquivo, chave: p.chave, dados: doc, pendencias, lido_por };
  return { json, pairedItem: { item: i } };
});
