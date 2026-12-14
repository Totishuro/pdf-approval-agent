# Roteiro do vídeo de demonstração (2 minutos)

Formato: gravação de tela com sua voz. Terminal à esquerda, navegador à direita. Fonte do terminal grande.

| Tempo | Na tela | O que falar |
|---|---|---|
| 0:00–0:15 | Caixa de entrada com os 7 e-mails (`samples/inbox` ou um cliente de e-mail) | "Toda semana alguém do financeiro abre e-mail por e-mail, baixa o PDF, digita na planilha e encaminha para aprovação. Eu montei um agente de IA que faz isso e só pede a decisão." |
| 0:15–0:35 | `pdfagent processar --modo ia --limpar` | "Ele lê cada e-mail, manda o PDF para o Claude e recebe os dados num formato validado: tipo, CNPJ, número, vencimento, valor e itens. Nota fiscal, pedido e boleto." |
| 0:35–0:55 | `pdfagent listar` | "A IA lê, mas quem decide é código. Aqui ele pegou três problemas: uma nota com total diferente da soma dos itens, uma nota repetida e um boleto de um CNPJ que não está no cadastro, num e-mail pedindo pagamento urgente. Isso é golpe de boleto clássico." |
| 0:55–1:10 | Abrir `dados/lancamentos.xlsx` | "Tudo vai para a planilha, com resumo por status e uma aba só com as pendências." |
| 1:10–1:35 | `pdfagent painel`, aprovar a nota da papelaria, recusar o boleto suspeito com motivo | "O gestor aprova ou recusa aqui. Ao aprovar, o agente responde o fornecedor no mesmo fio do e-mail. No boleto suspeito, ele recusa e não responde, para não confirmar ao golpista que o endereço existe." |
| 1:35–1:50 | Abrir `dados/saida/001_resposta_aprovado.eml` | "Nada é pago nem enviado sem uma pessoa decidir." |
| 1:50–2:00 | README no GitHub | "Código, testes e dados fictícios estão no GitHub. Se você tem uma rotina assim, me chama." |

## Antes de gravar

- Rode `pdfagent processar --modo ia --limpar` uma vez antes para conferir a credencial (`ant auth login`).
- Se não quiser usar IA na gravação, `--modo regras` mostra o mesmo resultado nos e-mails de exemplo.
- Deixe o navegador em `http://localhost:8000` e a planilha fechada (o agente regrava o arquivo).
- Depois de gravar, salve um print do painel como `docs/painel.png` e coloque no README.
