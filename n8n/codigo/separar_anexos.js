// Um item por PDF anexado. E-mails sem PDF ficam registrados como ignorados.
const saida = [];
const ignorados = [];

$input.all().forEach((item, idx) => {
  const j = item.json;
  const email = {
    de: typeof j.from === 'string' ? j.from : (j.from?.text ?? ''),
    assunto: j.subject ?? '',
    corpo: String(j.textPlain ?? j.text ?? '').slice(0, 4000),
    message_id: j.metadata?.['message-id'] ?? j.messageId ?? '',
    data: j.date ?? '',
  };
  const pdfs = Object.values(item.binary ?? {}).filter((b) => b.mimeType === 'application/pdf' || /\.pdf$/i.test(b.fileName ?? ''));
  if (!pdfs.length) {
    ignorados.push({ ...email, motivo: 'e-mail sem PDF anexo' });
    return;
  }
  for (const b of pdfs) {
    saida.push({
      json: { email, arquivo: b.fileName, chave: `${email.message_id}|${b.fileName}` },
      binary: { pdf: b },
      pairedItem: { item: idx },
    });
  }
});

if (saida.length) saida[0].json._ignorados = ignorados;
return saida;
