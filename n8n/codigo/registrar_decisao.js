// Registra a decisão do formulário, atualiza o estado e prepara a resposta ao remetente.
// Nada é enviado: a resposta vira um .eml na pasta de saída.
const cfg = $('Configuração').first().json;
const f = $('Formulário de aprovação').first().json;
const salvo = $input.first().json.data;
const estado = salvo && Array.isArray(salvo.lancamentos) ? salvo : { lancamentos: [], ignorados: [] };

const id = Number(f['Número do lançamento']);
const aprovar = f['Decisão'] === 'Aprovar';
const motivo = String(f['Motivo da recusa'] ?? '').trim();
const l = estado.lancamentos.find((x) => x.id === id);

let erro = null;
if (!l) erro = `O lançamento ${id} não existe.`;
else if (['aprovado', 'recusado'].includes(l.status)) erro = `O lançamento ${id} já foi decidido (${l.status}).`;
else if (!aprovar && !motivo) erro = 'Informe o motivo da recusa.';
if (erro) return [{ json: { ok: false, mensagem: erro } }];

l.status = aprovar ? 'aprovado' : 'recusado';
l.motivo = aprovar ? '' : motivo;
l.decidido_em = new Date().toISOString();

const arquivos = [{ nome: 'lancamentos.json', conteudo: JSON.stringify(estado, null, 2) }];
const golpe = l.pendencias.some((p) => p.includes('golpe'));
let mensagem = aprovar ? `Lançamento ${id} aprovado.` : `Lançamento ${id} recusado.`;
if (!aprovar && golpe) {
  // Responder a um possível golpista só confirma que o endereço funciona.
  mensagem += ' O remetente não foi respondido (possível golpe).';
} else {
  arquivos.push({
    nome: `${pad3(id)}_resposta_${l.status}.eml`,
    conteudo: montarEml({ de: cfg.remetente, para: l.email.de, assunto: `Re: ${l.email.assunto}`, corpo: respostaAoRemetente(l), emRespostaA: l.email.message_id }),
  });
  mensagem += ' A resposta ao remetente está na pasta de saída, pronta para revisar.';
}

const saida = [];
for (const a of arquivos) {
  const tipo = a.nome.endsWith('.json') ? 'application/json' : 'message/rfc822';
  saida.push({ json: { ok: true, mensagem, arquivo: a.nome }, binary: { data: await this.helpers.prepareBinaryData(Buffer.from(a.conteudo, 'utf8'), a.nome, tipo) } });
}
return saida;
