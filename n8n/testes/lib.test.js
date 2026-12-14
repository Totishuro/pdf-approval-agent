// Testes do código que roda nos nós "Code" do n8n. Rodar com: node --test n8n/testes
const test = require('node:test');
const assert = require('node:assert/strict');
const lib = require('../codigo/lib.js');

const FORNECEDORES = { '11222333000181': 'Papelaria Horizonte Ltda' };
const LINHA = '34191234546789012345767890123457116920000245000'; // boleto fictício, R$ 2.450,00, vence 15/01/2027

test('CNPJ: dígito verificador', () => {
  assert.equal(lib.cnpjValido('11.222.333/0001-81'), true);
  assert.equal(lib.cnpjValido('11222333000182'), false);
  assert.equal(lib.cnpjValido('11111111111111'), false);
});

test('linha digitável: valor e vencimento', () => {
  const info = lib.lerLinhaDigitavel(LINHA, '2027-01-15');
  assert.equal(info.valida, true);
  assert.equal(info.valor, 2450);
  assert.equal(info.vencimento, '2027-01-15');
  assert.equal(lib.lerLinhaDigitavel(LINHA.replace(/0$/, '1'), '2027-01-15').valida, false);
});

test('e-mail com pressa e troca de conta vira alerta de golpe', () => {
  assert.equal(lib.alertasDoEmail('URGENTE', 'Mudamos de banco, pague hoje na nova conta').length, 1);
  assert.equal(lib.alertasDoEmail('NF 4521', 'Segue a nota').length, 0);
});

test('validar: nota correta passa sem pendências', () => {
  const doc = lib.normalizarDocumento({
    tipo: 'nota_fiscal', emissor_cnpj: '11.222.333/0001-81', numero_documento: '4521',
    data_emissao: '2026-12-01', valor_total: '1.948,90',
    itens: [{ descricao: 'Papel', quantidade: 10, valor_unitario: 194.89 }],
  });
  assert.deepEqual(lib.validar(doc, FORNECEDORES, '2026-12-14'), []);
});

test('validar: soma errada e fornecedor desconhecido', () => {
  const doc = lib.normalizarDocumento({
    tipo: 'nota_fiscal', emissor_cnpj: '90.345.612/0001-09', numero_documento: '10233',
    valor_total: 3810, itens: [{ descricao: 'Peça', quantidade: 2, valor_unitario: 1590 }],
  });
  const pend = lib.validar(doc, FORNECEDORES, '2026-12-14');
  assert.ok(pend.some((p) => p.startsWith('Fornecedor não cadastrado')));
  assert.ok(pend.some((p) => p.startsWith('Soma dos itens')));
});

test('validar: boleto confere com a linha digitável', () => {
  const doc = lib.normalizarDocumento({
    tipo: 'boleto', emissor_cnpj: '11222333000181', numero_documento: 'dez',
    data_vencimento: '2027-01-15', valor_total: 2450, linha_digitavel: LINHA,
  });
  assert.deepEqual(lib.validar(doc, FORNECEDORES, '2026-12-14'), []);
  assert.ok(lib.validar({ ...doc, valor_total: 2500 }, FORNECEDORES, '2026-12-14')
    .some((p) => p.startsWith('Valor na linha digitável')));
});

test('resposta em .eml codifica o assunto com acento', () => {
  const eml = lib.montarEml({ de: 'a@x.example', para: 'b@y.example', assunto: 'Re: material de escritório', corpo: 'Olá' });
  assert.match(eml, /Subject: =\?UTF-8\?B\?/);
  assert.match(eml, /\r?\n\r?\nOlá/);
});
