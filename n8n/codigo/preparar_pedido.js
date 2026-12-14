// Monta o pedido para a IA escolhida em "Configuração".
// Ollama recebe o texto do PDF; o Claude recebe o PDF inteiro (lê também PDF escaneado).
const cfg = $('Configuração').first().json;
const saida = [];
const itens = $input.all();

for (let i = 0; i < itens.length; i++) {
  const j = itens[i].json;
  const texto = String(j.text ?? '').slice(0, 30000);
  const contexto = `Assunto do e-mail: ${j.email.assunto}\n\nCorpo do e-mail:\n${j.email.corpo}`;
  const novo = { email: j.email, arquivo: j.arquivo, chave: j.chave, texto, erro_pdf: j.error ?? null };
  if (j._ignorados) novo._ignorados = j._ignorados;

  if (cfg.provedor === 'ollama') {
    novo.pedido = {
      model: cfg.ollama_modelo,
      stream: false,
      format: ESQUEMA,
      options: { temperature: 0 },
      messages: [
        { role: 'system', content: INSTRUCOES },
        { role: 'user', content: `${contexto}\n\nTexto extraído do PDF:\n${texto}` },
      ],
    };
  } else if (cfg.provedor === 'claude') {
    const pdf = await this.helpers.getBinaryDataBuffer(i, 'pdf');
    novo.pedido = {
      model: cfg.claude_modelo,
      max_tokens: 16000,
      system: INSTRUCOES,
      // Extração é uma tarefa simples: esforço baixo gasta menos e responde mais rápido.
      output_config: { effort: 'low', format: { type: 'json_schema', schema: ESQUEMA } },
      // Se o modelo recusar por política, a API tenta o modelo reserva na mesma chamada.
      fallbacks: 'default',
      messages: [{
        role: 'user',
        content: [
          { type: 'document', source: { type: 'base64', media_type: 'application/pdf', data: pdf.toString('base64') } },
          { type: 'text', text: contexto },
        ],
      }],
    };
  }
  saida.push({ json: novo, binary: itens[i].binary, pairedItem: { item: i } });
}
return saida;
