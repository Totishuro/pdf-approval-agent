// Uma linha por lançamento, para a planilha lancamentos.xlsx.
const salvo = JSON.parse(Buffer.from((await this.helpers.getBinaryDataBuffer(0, 'data'))).toString('utf8'));
return salvo.lancamentos.map((l) => ({ json: linhaDaPlanilha(l) }));
