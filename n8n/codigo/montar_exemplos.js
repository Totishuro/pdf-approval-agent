// Junta os PDFs lidos da pasta com os e-mails fictícios de exemplo,
// no mesmo formato que o gatilho de e-mail (IMAP) entrega.
const EXEMPLOS = __EXEMPLOS__;

const pdfs = {};
for (const item of $input.all()) {
  const b = item.binary?.data;
  if (b) pdfs[b.fileName] = b;
}

return EXEMPLOS.map((e) => {
  const binary = {};
  e.anexos.forEach((nome, k) => {
    if (pdfs[nome]) binary[`attachment_${k}`] = { ...pdfs[nome], fileName: nome.split('__').pop() };
  });
  return {
    json: { from: e.de, to: e.para, date: e.data, subject: e.assunto, textPlain: e.corpo, metadata: { 'message-id': e.message_id } },
    binary,
  };
});
