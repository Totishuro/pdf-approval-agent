// Junta com o que já foi lançado: numera, marca duplicidade, pula o que já foi processado
// e prepara os arquivos de saída (estado em JSON e pedidos de aprovação em .eml).
const cfg = $('Configuração').first().json;
const salvo = $input.first().json.data;
const estado = salvo && Array.isArray(salvo.lancamentos) ? salvo : { lancamentos: [], ignorados: [] };
const rel = { novos: 0, repetidos: 0, revisar: 0, ignorados: 0 };
const arquivos = [];

let proximo = Math.max(0, ...estado.lancamentos.map((l) => l.id)) + 1;
const chaves = new Set(estado.lancamentos.map((l) => l.chave));

for (const { json: n } of $('Ler resposta e conferir').all()) {
  if (chaves.has(n.chave)) {
    rel.repetidos++;
    continue;
  }
  const pendencias = [...n.pendencias];
  const duplicado = estado.lancamentos.some((l) => n.dados.emissor_cnpj && l.dados.emissor_cnpj === n.dados.emissor_cnpj
    && l.dados.numero_documento === n.dados.numero_documento);
  if (duplicado) pendencias.push('Possível duplicidade: mesmo emissor e número já lançados');

  const l = {
    id: proximo++, chave: n.chave, recebido_em: new Date().toISOString(), email: n.email, arquivo: n.arquivo,
    lido_por: n.lido_por, dados: n.dados, pendencias,
    status: pendencias.length ? 'revisar' : 'aguardando_aprovacao', motivo: '', decidido_em: null,
  };
  estado.lancamentos.push(l);
  chaves.add(l.chave);
  rel.novos++;
  if (l.status === 'revisar') rel.revisar++;

  const corpo = `Chegou um documento de ${l.email.de} que precisa da sua aprovação.\n\n${resumoDocumento(l)}\n\n`
    + `Aprove ou recuse no formulário: ${cfg.url_aprovacao} (lançamento nº ${l.id})\n`
    + 'Nada é pago nem respondido ao remetente antes da sua decisão.';
  arquivos.push({
    nome: `${pad3(l.id)}_pedido_aprovacao.eml`,
    conteudo: montarEml({ de: cfg.remetente, para: cfg.aprovador, assunto: `${pendencias.length ? '[CONFERIR] ' : ''}Aprovação #${l.id}: ${l.email.assunto}`, corpo }),
  });
}

const ignoradosAntes = new Set(estado.ignorados.map((x) => x.message_id));
for (const ig of $('Separar anexos PDF').first().json._ignorados ?? []) {
  if (ignoradosAntes.has(ig.message_id)) continue;
  estado.ignorados.push(ig);
  rel.ignorados++;
}

arquivos.unshift({ nome: 'lancamentos.json', conteudo: JSON.stringify(estado, null, 2) });
const saida = [];
for (const a of arquivos) {
  const tipo = a.nome.endsWith('.json') ? 'application/json' : 'message/rfc822';
  saida.push({ json: { arquivo: a.nome, relatorio: rel }, binary: { data: await this.helpers.prepareBinaryData(Buffer.from(a.conteudo, 'utf8'), a.nome, tipo) } });
}
return saida;
