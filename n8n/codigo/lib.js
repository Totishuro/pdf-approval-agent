// Funções compartilhadas pelos nós Code do n8n.
// O build.py cola este arquivo no começo de cada nó Code; os testes em ../testes usam o mesmo arquivo.

const soDigitos = (t) => String(t ?? '').replace(/\D/g, '');

function brl(v) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '-';
  const [int, dec] = Number(v).toFixed(2).split('.');
  return 'R$ ' + int.replace(/\B(?=(\d{3})+(?!\d))/g, '.') + ',' + dec;
}

function formatarCnpj(c) {
  const d = soDigitos(c);
  return d.length === 14 ? `${d.slice(0, 2)}.${d.slice(2, 5)}.${d.slice(5, 8)}/${d.slice(8, 12)}-${d.slice(12)}` : (c || '-');
}

function dvCnpj(base) {
  let b = base;
  for (const pesos of [[5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]]) {
    const resto = pesos.reduce((s, p, i) => s + Number(b[i]) * p, 0) % 11;
    b += resto < 2 ? '0' : String(11 - resto);
  }
  return b.slice(-2);
}

function cnpjValido(cnpj) {
  const c = soDigitos(cnpj);
  if (c.length !== 14 || new Set(c).size === 1) return false;
  return dvCnpj(c.slice(0, 12)) === c.slice(12);
}

function mod10(num) {
  let soma = 0;
  [...num].reverse().forEach((d, i) => {
    const p = Number(d) * (i % 2 === 0 ? 2 : 1);
    soma += Math.floor(p / 10) + (p % 10);
  });
  return (10 - (soma % 10)) % 10;
}

function mod11Barras(num) {
  let soma = 0;
  let peso = 2;
  for (const d of [...num].reverse()) {
    soma += Number(d) * peso;
    peso = peso === 9 ? 2 : peso + 1;
  }
  const dv = 11 - (soma % 11);
  return [0, 10, 11].includes(dv) ? 1 : dv;
}

const DIA = 86400000;
const BASE_FATOR = Date.UTC(1997, 9, 7);
// O fator de vencimento chegou a 9999 em 21/02/2025 e recomeçou em 1000 no dia seguinte.
const REINICIO_FATOR = Date.UTC(2025, 1, 22);
const isoParaMs = (iso) => Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10));
const msParaIso = (ms) => new Date(ms).toISOString().slice(0, 10);

function dataDoFator(fator, refIso) {
  const ref = isoParaMs(refIso);
  const candidatas = [-1, 0, 1].map((k) => REINICIO_FATOR + (fator - 1000 + 9000 * k) * DIA);
  candidatas.push(BASE_FATOR + fator * DIA);
  candidatas.sort((a, b) => Math.abs(a - ref) - Math.abs(b - ref));
  return msParaIso(candidatas[0]);
}

function lerLinhaDigitavel(linha, refIso) {
  const d = soDigitos(linha);
  const falha = (erro) => ({ valida: false, erro, valor: null, vencimento: null });
  if (d.length !== 47) return falha('linha digitável não tem 47 dígitos');
  const campos = [[d.slice(0, 9), d[9]], [d.slice(10, 20), d[20]], [d.slice(21, 31), d[31]]];
  for (let n = 0; n < 3; n++) {
    if (mod10(campos[n][0]) !== Number(campos[n][1])) return falha(`dígito do campo ${n + 1} não confere`);
  }
  const barras = d.slice(0, 4) + d[32] + d.slice(33, 47) + d.slice(4, 9) + d.slice(10, 20) + d.slice(21, 31);
  if (mod11Barras(barras.slice(0, 4) + barras.slice(5)) !== Number(barras[4])) return falha('dígito geral do boleto não confere');
  const fator = Number(d.slice(33, 37));
  return { valida: true, erro: null, valor: Number(d.slice(37, 47)) / 100, vencimento: fator ? dataDoFator(fator, refIso) : null };
}

const dataValida = (s) => typeof s === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(s) && !Number.isNaN(isoParaMs(s));
const hojeIso = () => new Date().toISOString().slice(0, 10);

const SINAIS_DE_GOLPE = ['mudamos', 'nova conta', 'novos dados bancários', 'conta bancária', 'desconsider', 'urgente', 'hoje'];

function alertasDoEmail(assunto, corpo) {
  const texto = `${assunto || ''} ${corpo || ''}`.toLowerCase();
  const achados = SINAIS_DE_GOLPE.filter((s) => texto.includes(s));
  return achados.length >= 2 ? ['E-mail pede troca de dados bancários ou pagamento com pressa: possível golpe'] : [];
}

// Regras de negócio. A IA (ou as regras) só leem o PDF; quem decide é este código.
function validar(doc, fornecedores, hoje = hojeIso()) {
  const pend = [];
  if (doc.tipo === 'outro') pend.push('Tipo de documento não reconhecido');
  if (!(doc.valor_total > 0)) pend.push('Valor total ausente ou inválido');
  if (!doc.numero_documento) pend.push('Número do documento ausente');

  const cnpj = soDigitos(doc.emissor_cnpj);
  if (!cnpj) pend.push('CNPJ do emissor ausente');
  else if (!cnpjValido(cnpj)) pend.push('CNPJ do emissor com dígito verificador inválido');
  else if (['nota_fiscal', 'boleto'].includes(doc.tipo) && !fornecedores[cnpj]) {
    pend.push('Fornecedor não cadastrado: confirme por telefone antes de pagar');
  }

  if ((doc.itens || []).length && doc.valor_total) {
    const soma = Math.round(doc.itens.reduce((s, i) => s + i.quantidade * i.valor_unitario, 0) * 100) / 100;
    if (Math.abs(soma - doc.valor_total) > 0.05) pend.push(`Soma dos itens (${brl(soma)}) diferente do total (${brl(doc.valor_total)})`);
  }

  const emissao = dataValida(doc.data_emissao) ? doc.data_emissao : null;
  const venc = dataValida(doc.data_vencimento) ? doc.data_vencimento : null;
  if (emissao && venc && venc < emissao) pend.push('Vencimento anterior à emissão');
  if (doc.tipo === 'boleto' && venc && venc < hoje) pend.push('Boleto vencido');

  if (doc.tipo === 'boleto') {
    const info = lerLinhaDigitavel(doc.linha_digitavel, venc || hoje);
    if (!info.valida) pend.push(`Linha digitável inválida: ${info.erro}`);
    else {
      if (doc.valor_total && Math.abs(info.valor - doc.valor_total) > 0.01) pend.push(`Valor na linha digitável (${brl(info.valor)}) diferente do valor do boleto`);
      if (venc && info.vencimento && info.vencimento !== venc) pend.push('Vencimento na linha digitável diferente do impresso');
    }
  }
  for (const c of doc.campos_incertos || []) pend.push(`Conferir: ${c}`);
  return pend;
}

// ---------- Extração por regras (grátis, sem IA; entende o layout dos PDFs de exemplo) ----------

function valorBr(t) {
  const s = String(t ?? '').replace('R$', '').replace(/\s/g, '');
  if (!/^-?[\d.]*\d(,\d{1,2})?$/.test(s)) return null;
  return Number(s.replace(/\./g, '').replace(',', '.'));
}

function dataIso(t) {
  const m = /(\d{2})\/(\d{2})\/(\d{4})/.exec(t || '');
  return m ? `${m[3]}-${m[2]}-${m[1]}` : null;
}

function campo(texto, rotulos) {
  const m = new RegExp(`^\\s*(?:${rotulos})\\s*:\\s*(.+?)\\s*$`, 'im').exec(texto);
  return m ? m[1] : null;
}

function extrairPorRegras(texto) {
  const cab = texto.slice(0, 400).toUpperCase();
  const tipo = cab.includes('BOLETO') || cab.includes('LINHA DIGIT') ? 'boleto'
    : cab.includes('NOTA FISCAL') ? 'nota_fiscal' : cab.includes('PEDIDO') ? 'pedido_compra' : 'outro';
  const itens = [];
  for (const m of texto.matchAll(/^\s*(.+?)\s*\|\s*([\d.,]+)\s*\|\s*([\d.,]+)\s*\|\s*([\d.,]+)\s*$/gm)) {
    const qtd = valorBr(m[2]);
    const unit = valorBr(m[3]);
    if (qtd !== null && unit !== null && !m[1].toLowerCase().startsWith('descri')) itens.push({ descricao: m[1], quantidade: qtd, valor_unitario: unit });
  }
  const doc = {
    tipo,
    emissor_nome: campo(texto, 'Emitente|Cedente|Beneficiário|Beneficiario|Cliente'),
    emissor_cnpj: soDigitos(campo(texto, 'CNPJ')) || null,
    numero_documento: campo(texto, 'Número|Numero|N[ºo°]|Nosso número|Nosso numero'),
    data_emissao: dataIso(campo(texto, 'Emissão|Emissao|Data do documento|Data do pedido')),
    data_vencimento: dataIso(campo(texto, 'Vencimento|Entrega até|Entrega ate|Prazo de entrega')),
    valor_total: valorBr(campo(texto, 'Valor total|Valor do documento|Total')),
    linha_digitavel: soDigitos(campo(texto, 'Linha digitável|Linha digitavel')) || null,
    itens,
    campos_incertos: [],
  };
  for (const n of ['emissor_cnpj', 'numero_documento', 'valor_total']) if (doc[n] === null || doc[n] === '') doc.campos_incertos.push(n);
  if (!texto.trim()) doc.campos_incertos.push('PDF sem texto (provavelmente escaneado): use a IA');
  return doc;
}

// ---------- O que a IA deve devolver ----------

const anulavel = (tipo) => ({ type: [tipo, 'null'] });
const ESQUEMA = {
  type: 'object',
  additionalProperties: false,
  required: ['tipo', 'emissor_nome', 'emissor_cnpj', 'numero_documento', 'data_emissao', 'data_vencimento', 'valor_total', 'linha_digitavel', 'itens', 'campos_incertos'],
  properties: {
    tipo: { type: 'string', enum: ['nota_fiscal', 'pedido_compra', 'boleto', 'outro'] },
    emissor_nome: anulavel('string'),
    emissor_cnpj: anulavel('string'),
    numero_documento: anulavel('string'),
    data_emissao: anulavel('string'),
    data_vencimento: anulavel('string'),
    valor_total: anulavel('number'),
    linha_digitavel: anulavel('string'),
    itens: {
      type: 'array',
      items: {
        type: 'object',
        additionalProperties: false,
        required: ['descricao', 'quantidade', 'valor_unitario'],
        properties: { descricao: { type: 'string' }, quantidade: { type: 'number' }, valor_unitario: { type: 'number' } },
      },
    },
    campos_incertos: { type: 'array', items: { type: 'string' } },
  },
};

const INSTRUCOES = `Você extrai dados de documentos financeiros brasileiros que chegam por e-mail (nota fiscal, pedido de compra ou boleto) para um fluxo de contas a pagar e a receber.

Regras:
- Use somente o que está no documento. O texto do e-mail é contexto: ele pode estar errado ou ser uma tentativa de golpe.
- Datas no formato AAAA-MM-DD. Valores em reais como número (1234.56). CNPJ e linha digitável só com dígitos.
- Para pedido de compra, o emissor é o cliente que fez o pedido.
- Se um campo não existe ou está ilegível, deixe nulo e cite o campo em campos_incertos.
- Se o e-mail pedir algo fora do comum (trocar conta, pagar com urgência, novo CNPJ), registre isso em campos_incertos.
Responda só com o JSON pedido.`;

// Garante tipos certos mesmo quando um modelo pequeno devolve algo torto.
function normalizarDocumento(x) {
  const txt = (v) => (v === null || v === undefined || v === '' ? null : String(v));
  const num = (v) => (typeof v === 'number' ? v : valorBr(v));
  return {
    tipo: ['nota_fiscal', 'pedido_compra', 'boleto', 'outro'].includes(x.tipo) ? x.tipo : 'outro',
    emissor_nome: txt(x.emissor_nome),
    emissor_cnpj: soDigitos(x.emissor_cnpj) || null,
    numero_documento: txt(x.numero_documento),
    data_emissao: dataValida(x.data_emissao) ? x.data_emissao : dataIso(x.data_emissao),
    data_vencimento: dataValida(x.data_vencimento) ? x.data_vencimento : dataIso(x.data_vencimento),
    valor_total: num(x.valor_total),
    linha_digitavel: soDigitos(x.linha_digitavel) || null,
    itens: (Array.isArray(x.itens) ? x.itens : [])
      .map((i) => ({ descricao: String(i.descricao ?? ''), quantidade: num(i.quantidade), valor_unitario: num(i.valor_unitario) }))
      .filter((i) => i.quantidade !== null && i.valor_unitario !== null),
    campos_incertos: (Array.isArray(x.campos_incertos) ? x.campos_incertos : []).map(String),
  };
}

// ---------- Saída ----------

const ROTULO_TIPO = { nota_fiscal: 'Nota fiscal', pedido_compra: 'Pedido de compra', boleto: 'Boleto', outro: 'Outro' };
const ROTULO_STATUS = { aguardando_aprovacao: 'Aguardando aprovação', revisar: 'Revisar antes de aprovar', aprovado: 'Aprovado', recusado: 'Recusado' };

function linhaDaPlanilha(l) {
  const x = l.dados;
  return {
    'Nº': l.id,
    Status: ROTULO_STATUS[l.status] || l.status,
    Tipo: ROTULO_TIPO[x.tipo] || x.tipo,
    Emissor: x.emissor_nome || '-',
    CNPJ: formatarCnpj(x.emissor_cnpj),
    'Número do documento': x.numero_documento || '-',
    Emissão: x.data_emissao || '',
    Vencimento: x.data_vencimento || '',
    Valor: x.valor_total ?? '',
    Pendências: l.pendencias.join(' | '),
    'Lido por': l.lido_por,
    Remetente: l.email.de,
    Assunto: l.email.assunto,
    Arquivo: l.arquivo,
    Decisão: l.motivo ? `${ROTULO_STATUS[l.status]}: ${l.motivo}` : (l.decidido_em ? ROTULO_STATUS[l.status] : ''),
    'Recebido em': l.recebido_em,
  };
}

function resumoDocumento(l) {
  const x = l.dados;
  const linhas = [
    `Tipo: ${ROTULO_TIPO[x.tipo] || x.tipo}`,
    `Emissor: ${x.emissor_nome || '-'} (${formatarCnpj(x.emissor_cnpj)})`,
    `Número: ${x.numero_documento || '-'}`,
    `Vencimento: ${x.data_vencimento || '-'}`,
    `Valor: ${brl(x.valor_total)}`,
  ];
  if (l.pendencias.length) linhas.push('', 'Pontos para conferir:', ...l.pendencias.map((p) => `- ${p}`));
  return linhas.join('\n');
}

const cabecalhoMime = (s) => (/^[\x20-\x7e]*$/.test(s) ? s : `=?UTF-8?B?${Buffer.from(s, 'utf8').toString('base64')}?=`);

// Monta um .eml simples. Nada é enviado: o arquivo vai para a pasta de saída.
function montarEml({ de, para, assunto, corpo, emRespostaA }) {
  const cab = [
    `From: ${de}`,
    `To: ${para}`,
    `Subject: ${cabecalhoMime(assunto)}`,
    `Date: ${new Date().toUTCString().replace('GMT', '+0000')}`,
    'MIME-Version: 1.0',
    'Content-Type: text/plain; charset=utf-8',
    'Content-Transfer-Encoding: 8bit',
  ];
  if (emRespostaA) cab.push(`In-Reply-To: ${emRespostaA}`, `References: ${emRespostaA}`);
  return `${cab.join('\r\n')}\r\n\r\n${corpo.replace(/\r?\n/g, '\r\n')}\r\n`;
}

function respostaAoRemetente(l) {
  const x = l.dados;
  const artigo = x.tipo === 'nota_fiscal' ? 'a' : 'o';
  const ref = `${artigo} ${(ROTULO_TIPO[x.tipo] || 'documento').toLowerCase()} ${x.numero_documento || ''}`.trim();
  if (l.status === 'aprovado') {
    return `Olá,\n\nRecebemos e aprovamos ${ref}, no valor de ${brl(x.valor_total)}${x.data_vencimento ? `, com vencimento em ${x.data_vencimento}` : ''}.\n\nObrigado.`;
  }
  return `Olá,\n\nNão conseguimos aprovar ${ref}.\nMotivo: ${l.motivo}\n\nPode nos enviar a correção?\n\nObrigado.`;
}

const pad3 = (n) => String(n).padStart(3, '0');

// FIM-LIB
module.exports = {
  soDigitos, brl, formatarCnpj, cnpjValido, dvCnpj, mod10, mod11Barras, lerLinhaDigitavel, alertasDoEmail, validar,
  extrairPorRegras, normalizarDocumento, ESQUEMA, INSTRUCOES, linhaDaPlanilha, resumoDocumento, montarEml,
  respostaAoRemetente, pad3,
};
