# Central de Postagem

Sistema próprio, sem mensalidade, que publica os posts das nossas páginas no Instagram e no Facebook e coleta os números de cada conta todo dia.

Roda de graça no **GitHub Actions**. Você aprova cada post pelo app do GitHub no celular.

## Como funciona

1. **O post chega na fila.** Cada post é uma pasta em `fila/` com as imagens (JPEG) e um `post.json` com conta, legenda, redes e horário. O Claude cria essas pastas e abre um *pull request*.
2. **Você aprova pelo celular.** No app do GitHub, abra o pull request, veja as imagens e a legenda e toque em **Merge**. O post fica com `"status": "aprovado"`.
3. **Ele sai na hora marcada.** A cada 30 minutos o GitHub roda `scripts/publicar.py`. Ele publica os posts aprovados cujo horário já chegou e grava o resultado no próprio `post.json`.
4. **Os números entram no painel.** Todo dia às 6:23, `scripts/coletar_metricas.py` grava os números de ontem em `dados/metricas.json`. O **Painel das Páginas** (`painel/index.html`, publicado em https://odontovida-stack.github.io/central-de-postagem/painel/) mostra seguidores, alcance e interações de cada conta e a fila de posts. Ele se atualiza sozinho.

Se algo der errado, o post fica com `"status": "erro"` e a mensagem do problema, e o GitHub manda um e-mail avisando. Nada é publicado duas vezes.

## O `post.json`

```json
{
  "conta": "brazilonabudget",
  "tipo": "carrossel",
  "redes": ["instagram", "facebook"],
  "quando": "2026-11-02T18:30:00-03:00",
  "status": "rascunho",
  "midias": ["01.jpg", "02.jpg", "03.jpg"],
  "textos_alternativos": ["Capa: What Rio really costs", "…", "…"],
  "legenda": "What does Rio really cost in 2026? …"
}
```

- `tipo`: `imagem`, `carrossel` (2 a 10 imagens) ou `reels` (1 vídeo .mp4).
- `status`: `rascunho` → `aprovado` → `publicado` (ou `erro`).
- `redes`: `instagram`, `facebook` e `tiktok`. O TikTok, por enquanto, só marca o post como "suba à mão", porque a API de postagem do TikTok exige um app auditado por eles. Isso fica para a fase 2.

Antes de aprovar, o GitHub confere sozinho cada post (`scripts/validar.py`): formato JPEG, proporção de 4:5 a 1,91:1, até 8 MB, legenda até 2.200 caracteres e até 30 hashtags.

## Instalação (uma vez só, uns 40 minutos)

### 1. Contas
- Cada página precisa de uma **conta profissional do Instagram** ligada a uma **Página do Facebook**.
- Crie um **Portfólio empresarial** em business.facebook.com e adicione todas as Páginas e contas do Instagram.

### 2. App e token da Meta
1. Em developers.facebook.com, crie um app do tipo **Empresa** e adicione o produto **Instagram** (login pelo Facebook).
2. No Portfólio empresarial, vá em **Usuários do sistema**, crie um usuário do sistema administrador e dê a ele acesso às Páginas e contas do Instagram.
3. Gere um token desse usuário do sistema com as permissões:
   `instagram_basic`, `instagram_content_publish`, `instagram_manage_insights`, `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `business_management`.
   Um token de usuário do sistema **não expira**, então não precisa renovar.
4. Os ids de cada conta são descobertos sozinhos: depois de criar os Secrets (passo 3.2), rode a ação **Descobrir ids das contas** na aba **Actions**. Ela casa cada Página com o `instagram_username` de `config/contas.json` e grava `instagram_user_id` e `facebook_page_id`.

### 3. GitHub
1. Crie o repositório **central-de-postagem** e suba esta pasta.
   O repositório precisa ser **público** para o Instagram conseguir baixar as imagens. Ali só ficam posts que vão ser públicos de qualquer jeito, e os tokens ficam guardados como *Secrets*, que ninguém vê.
2. Em **Settings → Secrets and variables → Actions → Secrets**, crie:
   `TOKEN_BRAZILONABUDGET`: o token do usuário do sistema **central-postagem** (portfólio Brazil on a Budget). Ele publica em todas as contas: os outros portfólios compartilham a Página e o Instagram com o portfólio Brazil on a Budget (Configurações › Parceiros) e os ativos compartilhados são atribuídos ao usuário do sistema. Não precisa de token novo.
3. Em **Variables** (opcional): `GRAPH_VERSION` (versão da API, padrão `v23.0`) e `DATA_INICIO` (primeiro dia das páginas, padrão `2026-11-02`).
4. Instale o app **GitHub** no celular e ative as notificações de pull request.

### 4. Teste
1. Na aba **Actions**, rode **Publicar posts aprovados** com **Só simular** marcado. Ele mostra o que publicaria, sem publicar.
2. Aprove o post de exemplo de `fila/` mudando o `quando` para daqui a 10 minutos.
3. Na próxima rodada ele sai de verdade. Confira no Instagram.

## Rodar no computador (opcional)

```
python scripts/validar.py
python scripts/publicar.py --simular
python scripts/coletar_metricas.py --simular
```

Não precisa instalar nada: só Python 3.10 ou mais novo.

## Limites da Meta
- Até 100 posts por conta a cada 24 horas no Instagram (nós usamos uns 2).
- Imagens precisam estar num endereço público. Por isso o repositório é público e as imagens são lidas direto do GitHub.

## Robô de agenda das páginas LLShop

As 5 páginas (@jogosnatela, @esportesnatela, @tudooqueestreia, @lancamentosdegames e @showsconfirmados) recebem toda semana uma **agenda** e um ou mais **destaques**.

1. **A pauta.** Toda quinta, o Claude apura a semana seguinte em fontes oficiais (CBF, UEFA, Conmebol, UFC, F1, Netflix, Nintendo, Eventim etc.). Ele grava tudo em `pauta/AAAA-MM-DD.json`, com a data da segunda-feira da semana.
2. **Os cards.** `python gerador/llshop.py pauta/AAAA-MM-DD.json` monta os cards no visual das páginas, com as fontes de `gerador/fontes`. Ele cria um post por card em `fila/`. Se um texto não couber no card, o robô para e avisa.
3. **A aprovação.** Tudo vai num pull request. Você confere as imagens e as legendas e faz o merge. Cada post sai no horário marcado no campo `quando`.

Para só ver as imagens, sem criar posts: `python gerador/llshop.py pauta/AAAA-MM-DD.json --previa` (elas ficam em `previa/`, que não vai para o GitHub).

Cada card da pauta tem:
- `tipo`: `agenda` (lista de até 6 itens) ou `destaque` (um evento).
- `quando`, `pilula`, `chamada`, `titulo`, `fonte`, `cta` e `legenda`.
- Na agenda: `itens`, cada um com `data`, `sub`, `titulo` e `detalhe`.
- No destaque: `grande` (uma data grande), `caixas` (2 pares título/valor), `linhas` (data, cidade, local) e `nota`.
- `tipo: pergunta` é o card de engajamento: `pilula`, `chamada`, `titulo` (a pergunta), `contexto` (opcional), `opcoes` (até 4, viram A, B, C e D), `fonte` e `cta`. A pessoa responde nos comentários.
- `tipo: texto` é o slide de comentário dos carrosséis: `pilula`, `chamada`, `titulo`, `texto` (um parágrafo curto), `topicos` (até 4) e `grande` (um número grande, opcional).
- `tipo: carrossel` junta vários cards num post só. Ele leva `quando`, `legenda`, `alt` (opcional) e `cards` (a lista de cards agenda/destaque, na ordem dos slides). É o que o card diário de 7h30 do @jogosnatela usa: resultados de ontem e jogos de hoje.

### Calendário das páginas LLShop (combinado em 29/10/2026)

Os posts diários saem do robô "Posts do dia" (roda à 0h41 e abre um pull request por dia) e só existem quando há novidade. No fim de semana e em feriado os jogos começam mais cedo, então o jogo do dia e o "hoje tem" saem de manhã (combinado em 31/10/2026); nenhum post de "hoje tem", jogo do dia ou palpite sai depois que o evento começou. As agendas semanais saem do robô semanal (quinta às 10h58).


| Página | Post | Quando |
|---|---|---|
| @jogosnatela | Resultados de ontem + jogos de hoje (carrossel) | Todo dia, 7h30 |
| @jogosnatela | Jogo do dia (só se houver jogo grande) | Seg a sex 17h · fim de semana e feriado: 4h antes do jogo (nunca antes das 8h) |
| @esportesnatela | Hoje tem (todos os esportes menos futebol de clubes: vôlei, basquete, atletismo, natação, tênis, F1, lutas, NFL, rúgbi e outros) | Seg a sex 11h · fim de semana e feriado: 8h |
| @lancamentosdegames | Sai hoje (lançamento grande) | 10h |
| @lancamentosdegames | Jogos grátis para resgatar (Epic toda quinta, Steam, GOG, PS Plus, Prime, Game Pass) | 14h |
| @tudooqueestreia | Estreia hoje | 12h |
| @showsconfirmados | Pré-venda hoje | 8h |
| @showsconfirmados | Venda abre amanhã (véspera de cada pré-venda grande) | 19h |
| @showsconfirmados | Show anunciado (no dia em que o show é confirmado) | 10h, ou 1h depois do anúncio |
| @showsconfirmados | Hoje tem show | 16h |
| @lancamentosdegames | Carrossel "O game da semana" | Terça, 19h |
| @tudooqueestreia | Carrossel "As estreias mais esperadas" (streaming + cinema) | Quarta, 20h |
| @lancamentosdegames | Carrossel "O grátis da semana: vale resgatar?" | Quinta, 16h |
| @showsconfirmados | Carrossel "O show da semana" | Quinta, 19h |
| @jogosnatela | Carrossel "O jogo da semana" | Sexta, 19h |
| @esportesnatela | Carrossel "O evento da semana" | Sábado, 10h |
| @esportesnatela | Série "Frente a Frente" (card `frente`: dois lados, número grande, comparação linha a linha + pergunta; números conferidos em 2 fontes, sem foto de pessoa e sem escudo) | Quarta, 19h30 |
| Todas | Notícia do dia: desfalque, líder, campeão, recorde (inclusive de bilheteria, vendas e público) ou fato curioso, só quando houver | 10h30, 13h ou 15h, até 1 por página por dia |
| Todas | Perguntas para o público: palpite antes de um evento grande, "o que achou?" depois, e 1 enquete fixa por semana (ver o robô "Posts do dia") | 12h ou 20h, até 1 por página por dia |
| @jogosnatela | Agenda da semana | Segunda, 12h |
| @esportesnatela | Agenda da semana | Segunda, 12h30 |
| @lancamentosdegames | Lançamentos da semana | Segunda, 9h |
| @showsconfirmados | Shows da semana ou do mês | Segunda, 19h |
| @showsconfirmados | Vendas da semana (pré-vendas e vendas que abrem na semana) | Segunda, 12h |
| @showsconfirmados | Próximos meses (shows e festivais dos 3 a 6 meses seguintes) | Dia 1º, 10h |
| @tudooqueestreia | Estreias da semana (sexta a quinta) | Sexta, 9h |
| Todas | Destaques | 18h, de terça a sábado |

### Agenda completa do dia (tipo `grade`)

Post diário do @esportesnatela às **07:00**: um carrossel com a agenda do dia inteiro, todos os esportes, em tabela.

- Cada card tem até **12 linhas**: `{"hora": "09h00", "esporte": "tenis", "competicao": "Masters 1000 Paris · 1ª rodada", "jogo": "Musetti x Hurkacz", "canal": "ESPN 2"}`.
- Esportes com cor própria: futebol, tenis, volei, basquete, f1, automobilismo, nfl, lutas, atletismo, natacao, surfe, rugby, outros.
- Use de 2 a 4 cards (títulos "Agenda completa 1/3", "2/3"...), em ordem de horário; mire 25 a 35 eventos.
- Só entra evento com horário e canal conferidos em fonte oficial ou grande veículo. Canal incerto: "a confirmar".
- Inclua canais grátis (YouTube, CazéTV, GOAT, TV aberta) quando houver e marque a linha com `"gratis": true`: aparece o selo verde GRÁTIS. É o que mais faz o post ser salvo.
- Legenda: os destaques do dia em 3 a 5 linhas + "Salve para consultar durante o dia" + "📲 Receba a agenda no WhatsApp: link na bio".
- Canal de WhatsApp do @esportesnatela: https://whatsapp.com/channel/0029VbEifluBFLgRGCjIEd41 (o Luiz cola a agenda do dia lá; o robô manda o texto pronto na mensagem do PR).

#### Modo férias
Desde 09/11/2026 (pedido do Luiz, de férias): com `config/ferias.json` em `"ativo": true`, o PR "Posts do dia" também é mesclado sozinho pelo **Conferir post novo**, com as mesmas regras dos fixos (conferência passando e só arquivos de post). Para voltar a aprovar à mão, troque `ativo` para `false` (ou ponha uma data em `ate`).

#### Posts fixos saem sozinhos
Desde 04/11/2026, os posts FIXOS do dia (agenda completa do @esportesnatela, jogos de hoje do @jogosnatela e Tudo grátis do @lancamentosdegames) vêm num PR à parte, com título "Posts fixos DD/MM (automático)". Quando a conferência (`validar.py`) passa e o PR só mexe em `fila/`, `pauta/diario/` e `config/times.json`, o workflow **Conferir post novo** faz o merge sozinho. O resto continua no PR "Posts do dia", esperando o Luiz.

## Jogo do dia e selo grátis no card `agenda`

- Num item de agenda, `"destaque": true` põe a borda colorida e o rótulo "★ JOGO DO DIA" (use em 1 item por card, o maior jogo de hoje).
- `"gratis": true` põe o selo GRÁTIS ao lado do detalhe (jogo em TV aberta ou streaming grátis).

### Placar com selos dos times (tipo `placar`)

Para resultados, o card `placar` agrupa os jogos por competição e mostra o selo de cada time: a sigla nas cores do clube.
**Nunca o escudo:** o escudo é marca registrada do clube. Usar escudo em post sem licença pode derrubar o post ou a página, e a Meta pune isso.
- Cores e siglas: `config/times.json`. Um time que não está na lista sai com as 3 primeiras letras num selo cinza.
- Formato: `{"tipo": "placar", "chamada": "RESULTADOS DE ONTEM", "titulo": "Placar final", "grupos": [{"competicao": "Libertadores", "jogos": [{"casa": "Flamengo", "gc": 3, "fora": "Cusco FC", "gf": 0}]}], "destaque": "…", "fonte": "…", "cta": "…"}`.
- Cabem até 8 jogos por card. O vencedor fica em branco e o perdedor em cinza.
- **Mata-mata (corrigido em 09/11/2026, pedido do Luiz):** quando o jogo foi para os pênaltis ou decidiu uma vaga no agregado, acrescente `"pc"` e `"pf"` (gols nos pênaltis da casa e de fora) e `"avanca": "casa"` ou `"fora"` (quem se classificou). Quem avança fica em branco, mesmo que tenha perdido o jogo, e o card mostra embaixo, na cor da página, "Pênaltis: 4 × 5 · Palmeiras avança". Exemplo: `{"casa": "Vasco", "gc": 2, "fora": "Palmeiras", "gf": 1, "pc": 4, "pf": 5, "avanca": "fora"}`. Sem pênaltis mas com classificação no agregado, use só `"avanca"` (e, se quiser, `"avanca_txt": "Palmeiras avança no agregado (3 × 2)"`). Nunca deixe quem se classificou em cinza.

### Post especial de CAMPEÃO (tipo `campeao`, pedido do Luiz em 29/11/2026)

**Regra:** sempre que um time, seleção ou atleta for campeão de uma competição que a página cobre, sai um post especial de CAMPEÃO. Isso vale para final de campeonato, título matemático, cinturão, GP que decide o título, 500 Milhas, prova de 24 horas, final de tênis e medalha de ouro de brasileiro em Mundial ou Olimpíada. Futebol de clubes vai no @jogosnatela; os outros esportes, no @esportesnatela.
- **Prioridade:** o post de CAMPEÃO substitui a "NOTÍCIA DO DIA" do tipo CAMPEÃO e **não conta** no limite de 4 posts por página por dia. Nunca deixe um título grande sem post.
- **Quando:** até 2 horas depois do fim da decisão. Se a decisão terminar depois das 23h, o post sai às 08:00 do dia seguinte. A tarefa "Posts do dia" faz os títulos decididos no dia anterior. Para títulos grandes (Brasileirão, Libertadores, Copa do Brasil, Champions, Seleção, F1, NBA, NFL, UFC com brasileiro), o horário é 08:00 do dia seguinte, se ainda não houver post.
- **Formato:** carrossel com sufixo `campeao`:
  1. card `campeao`: pílula "CAMPEÃO", chamada "<COMPETIÇÃO ANO>", `time` (nome igual ao de `config/times.json`; para atleta ou seleção fora da lista, informe `sigla` e `cores`), título "<Time> é campeão", `numero` + `numero_rotulo` ("4º" + "título da Libertadores"), `decisao` ("Final: A 2 × 1 B") e até 4 `caixas` (campanha, artilheiro ou destaque, técnico, jejum ou recorde);
  2. card `texto` "COMO FOI A CAMPANHA", com 3 ou 4 tópicos de fatos confirmados;
  3. card `pergunta`: "Quem foi o melhor do título?" (2 a 4 opções).
- **Legenda:** 1ª linha "🏆 <TIME> É CAMPEÃO <da competição>!", o placar ou resultado, o número de títulos, 2 ou 3 linhas da campanha, "💬 Comente 🏆 se você torceu", "📤 Mande para quem torce com você", "Siga @<página>…" e 4 a 6 hashtags.
- **Regras:** todo número (títulos, campanha, artilharia) é conferido em 2 fontes (site oficial da liga ou federação + grande veículo). Nada de escudo, logo, troféu com marca ou foto de atleta: o campeão aparece só pelo selo e pelas cores. Tom de parabéns, sem provocar o rival.
- **Aprovação:** como os outros posts PARA APROVAR. No modo férias, sai sozinho.

## Fotos e engajamento (combinado em 29/10/2026)

**Rodízio de fotos (15/11/2026):** para o fundo não ficar repetido, o gerador troca sozinho a foto quando ela é de um grupo de `config/fotos_grupos.json` (estreia, games, shows) e apareceu nos últimos 6 posts da página. No card dá para pedir `"foto": "grupo:estreia"` para ele escolher a foto do grupo usada há mais tempo. A foto `streaming-sofa` (pessoa identificável) não é mais usada: é sempre trocada por uma do grupo estreia. Cada post.json guarda em `"fotos"` as fotos usadas.

### Para ganhar SEGUIDORES, não só curtidas (pedido do Luiz em 26/12/2026)

O problema: os posts têm curtida, visualização e salvamento, mas quase ninguém segue. As 5 regras abaixo valem para todos os robôs de post.
1. **Promessa no 1º slide e na 2ª linha da legenda.** O gerador LLShop faz isso sozinho a partir de `config/promessas.json`: a faixa "🔔 Todo dia às 7h…" vai no topo do 1º slide e a frase longa entra como 2ª linha da legenda. Para desligar num post: `"sem_promessa": true`. O Brazil on a Budget e o Brasil 23:59 escrevem a promessa à mão na 2ª linha da legenda ("🔔 A new real-price tip every day: follow @brazil.onabudget" / "🔔 Todo dia um número oficial do Brasil: siga @brasil.2359").
2. **Série com continuação.** Todo post termina anunciando o próximo, com dia e hora reais: "Amanhã às 20h: o duelo da final", "Sexta: as estreias da semana". Mantenha a numeração das séries ("Tudo grátis agora #12", "Era 1 × Hoje #4"). Só anuncie o que já está na agenda dos robôs.
3. **Um motivo para visitar o perfil.** Em 1 de cada 3 posts, deixe uma parte para o perfil, com algo útil de verdade: "a lista completa de onde assistir está no post fixado" ou "o guia completo está no link da bio". Nunca esconda a informação principal do post (o slide 2 continua entregando o conteúdo).
4. **A DM pede para seguir.** As respostas automáticas (`config/respostas.json`) entregam o material e terminam com "🔔 Segue a página: todo dia tem mais". Todo post com CTA de palavra-chave (LINK, AGENDA, GUIDE) ajuda a converter.
5. **Medir seguidores por post.** A coleta de cada post (`scripts/coletar_posts.py`) passa a buscar `seguidores_ganhos` (follows) e `visitas_perfil` (profile_visits) no Instagram. A reunião de segunda usa esses dois números para decidir o que DOBRAR: post que traz seguidor vale mais que post que só tem curtida.

### Fotos de fundo
- O robô de fotos (`.github/workflows/fotos.yml`) baixa fotos de licença livre (Wikimedia Commons, CC0/CC BY/CC BY-SA) pedidas em `fotos/pedidos.json` e grava `fotos/banco/<nome>.jpg` + `.json` (autor, licença, crédito). O log da última busca fica em `fotos/ultimo-log.txt`.
- Nos cards LLShop, qualquer card aceita `"foto": "<nome>"`. O gerador põe a foto com camada escura, escreve o crédito no canto do card e acrescenta "📷 Foto: autor · licença, Wikimedia Commons" no fim da legenda.
- Fotos disponíveis para as páginas LLShop: `estadio-maracana`, `futebol-gramado`, `basquete-quadra`, `formula1-pista`, `show-plateia`, `cinema-sala`, `streaming-sofa`, `game-controle` (veja a lista atual em `fotos/banco/`).
- Use foto só em capa de carrossel, destaque e pergunta. Agenda fica sem foto (é muito texto).
- Só cenas genéricas: estádio, quadra, pista, plateia, sala de cinema, controle. NUNCA foto de pessoa famosa (atleta, artista, ator), escudo, logo, pôster, capa de jogo ou print de filme.
- Precisa de foto nova? Acrescente o pedido em `fotos/pedidos.json` (o robô roda sozinho quando o arquivo muda) e, nesse dia, faça o card sem foto.

### Táticas de engajamento
1. Todo carrossel termina sozinho com o slide "Esse post pode não aparecer de novo" (siga · ative as notificações · salve e mande). Para desligar num carrossel: `"sem_seguir": true`.
2. Capa com promessa e número: "5 jogos grátis para resgatar até quinta", "Os 4 shows esgotados de novembro".
3. O slide 2 já entrega a informação principal. Nada de enrolação antes do conteúdo.
4. Legenda em 4 partes: 1ª linha com o gancho, depois a informação, depois "📌 Salve para não esquecer" e "📤 Mande para quem <torce/joga/vai ao show> com você", e por fim a pergunta para os comentários e as hashtags.
5. Responder os comentários na primeira hora ajuda o alcance. Na legenda, faça uma pergunta fácil de responder com uma palavra ou letra (A, B, C).
6. Séries com nome fixo ("O JOGO DA SEMANA", "O GRÁTIS DA SEMANA") criam hábito: mantenha sempre o mesmo nome e dia.
7. **Obrigatório (23/11/2026):** antes de montar qualquer post, leia `docs/aprendizados-conteudo.md`, principalmente as seções 2, 4, 5 e 12 (cirurgião de ganchos com nota mínima 38/50, roteiro gancho → tensão → entrega → curiosidade → prova → virada → recompensa → CTA, e a função de cada post). No corpo do PR, mostre por post o gancho escolhido com a nota e a função (alcance, autoridade, relacionamento ou conversão).

## Robô de vídeo do YouTube (The American File e BHC)

Cada vídeo é uma pasta `youtube/<canal>/<nome>/` (canal `taf` ou `bhc`) com:
`video.json` (título, data e hora, tags, voz, status), `roteiro.md`, `narracao.json` (um bloco por PART),
`descricao.txt`, `slides.json`, `thumb.json` e, se tiver Short, `short.json`.

Fluxo:
1. O Claude cria a pasta num branch e abre um PR com `"status": "aprovado"`.
2. O Luiz confere e faz o merge.
3. O workflow `youtube.yml`:
   - narra os blocos pela API do ElevenLabs (pula os que já estão em `audio/`);
   - gera os slides e a thumbnail;
   - monta o MP4 e o Short;
   - envia os dois ao YouTube como **privados e agendados**: o Short 24 h antes do vídeo longo, ambos com "não é para crianças" e "conteúdo sintético" marcados.
4. O resultado (`video_id`, `status: agendado`) volta gravado no `video.json`.

Sem as chaves do YouTube, o robô para depois de montar. O MP4 fica nos artefatos da execução (Actions → a execução → Artifacts), para conferir e subir à mão.

Secrets necessários (Settings → Secrets and variables → Actions):
- `ELEVENLABS_API_KEY`: ElevenLabs → Profile → API Keys.
- `YT_CLIENT_ID` e `YT_CLIENT_SECRET`: Google Cloud → APIs e serviços → Credenciais → ID do cliente OAuth (tipo "App para computador" ou "Aplicativo da Web").
- `YT_REFRESH_TOKEN_TAF` e `YT_REFRESH_TOKEN_BHC`: um por canal, gerado no OAuth Playground com o escopo `https://www.googleapis.com/auth/youtube.upload`.

Para publicar a tela de consentimento, ponha o app do Google Cloud "Em produção", e não "Em teste". Em teste, o token vence em 7 dias.

Thumbnail personalizada só funciona em canal verificado por telefone (youtube.com/verify).

### O que funciona no YouTube (dados de 20/11/2026)
- **TAF:** os 3 vídeos com mais views são Shorts que juntam a notícia de hoje com a última vez que aconteceu ("California just
  moved to empty death row. It happened once before.": 413; "The closest Senate race in history came down to 2 votes": 298;
  "The US spends $1 trillion a year on its military": 149). Os vídeos longos ficaram entre 2 e 6 views. **Dobrar** esse
  formato de Short: gancho com fato de hoje + "a última vez foi em AAAA" no título e nos 2 primeiros segundos.
- Todo Short que acompanha um longo termina apontando para ele ("Full story on the channel") e o longo é ligado ao Short no
  YouTube Studio (vídeo relacionado).
- **BHC:** o melhor foi o longo do Churchill (35 views). Testar ganchos de "o que quase aconteceu".
- **Regra de originalidade:** os dois canais são feitos com IA. Cada vídeo precisa de ângulo, roteiro e análise próprios;
  variar estrutura, abertura e ritmo; nunca publicar em série vídeos com o mesmo molde. O YouTube pune conteúdo repetitivo
  ou produzido em massa.
- Roteiro: gancho nos primeiros 5 a 15 s, prova rápida, quebra de padrão a cada 20 a 30 s, teaser no meio e final que leva
  ao próximo vídeo. Título, thumbnail (no máximo 4 palavras) e gancho são planejados juntos.

### Fotos de fundo nos slides (combinado em 30/10/2026)
- Qualquer slide do `slides.json` aceita `"foto": "<nome>"`: a foto `fotos/banco/<nome>.jpg` entra de fundo, em tela cheia, sob um véu escuro na cor do tema (azul-marinho no TAF, sépia no BHC), e o crédito "Photo: autor · licença · Wikimedia Commons" fica no canto de baixo, à direita. Opcional: `"foto_pos": "center 30%"` para mudar o enquadramento.
- Se a foto ainda não foi baixada, o slide sai igual a antes (sem foto) e o robô só avisa no log.
- O robô do YouTube acrescenta no fim da descrição a seção "PHOTOS" com os créditos das fotos usadas, sem passar de 5000 caracteres (o que não couber fica só no crédito da tela, e o log avisa). A descrição final também vai nos artefatos (`descricao.txt`).
- Pedido de foto para vídeo: em `fotos/pedidos.json`, com nome começando pelo vídeo (`yt-taf001-...`, `yt-bhc002-...`) e `"formato": "paisagem"` (o robô de fotos procura fotos largas e recorta 1920 x 1080).
- Use foto em capa, capítulo, número e citação curta. Nunca em citação longa, gráfico, lista ou cartões.
- Só lugares, prédios, navios, aviões, documentos, mapas, paisagens, objetos e multidões vistas de longe. NUNCA foto em que o assunto é uma pessoa identificável (Churchill, Einstein, os Wright, políticos...), criança, logo ou marca.
- Toda foto baixada precisa ser conferida antes de aprovar o vídeo. Foto ruim: apague o `.jpg` e o `.json` e mude `"opcao"` para 2, 3... no pedido.

## Páginas de links da bio (afiliados)

- Cada perfil tem uma página `links/<conta>.html` (ex.: `https://odontovida-stack.github.io/central-de-postagem/links/brazilonabudget.html`). Ela entra no lugar do link da bio. O GitHub Pages precisa estar ligado: Settings → Pages → main / root.
- **Links fixos** (loja Payhip, guias, pacote): em `config/links.json`. Loja Payhip: https://payhip.com/QuickBudgetGuides (19 produtos EN/ES). Desde 04/11 os 21 guias (EN e ES) estão no Payhip; o Gumroad continua no ar, mas os links apontam para o Payhip.
- **Links de cada post** (afiliado do jogo grátis, do passeio, do produto): no card da pauta, campo `"links": [{"titulo": "Resgatar na Epic", "url": "https://..."}]`. O gerador copia para o `post.json`.
- O workflow `links.yml` refaz as páginas sozinho a cada mudança na fila e mostra os 12 links mais recentes de cada perfil.
- Toda página leva o aviso de link de afiliado, exigido pela lei americana (FTC) e pelas plataformas.
- Os links de afiliado usam `rel="sponsored"`.
- **Amazon Associados:** tag `llshop0d-20` (em `config/afiliados.json`). Link de produto: `https://www.amazon.com.br/dp/<ASIN>?tag=llshop0d-20`. Post com link da Amazon leva na legenda: "Como Associado da Amazon, ganho com compras qualificadas." Meta da Amazon: 3 vendas nos primeiros 180 dias.

### Resposta automática a comentários
Desde 04/11/2026, a cada 5 minutos (junto com a publicação), `scripts/responder.py` olha os comentários dos posts dos últimos 14 dias. Quando alguém comenta uma palavra-chave de `config/respostas.json` (ex.: GUÍA ou GUIDE no @brazil.onabudget, AGENDA no @esportesnatela), o robô manda a DM com o link e responde no comentário. Cada comentário só é respondido uma vez (`dados/respondidos.json`, guardado por 90 dias). Para mudar textos ou palavras, edite `config/respostas.json`; para desligar uma regra, ponha `"ativo": false`.

### TikTok: posts como rascunho
Desde 04/11/2026, todo post com `"tiktok"` em `redes` vai como **rascunho** para a caixa de entrada da conta de TikTok da página (Content Posting API, modo MEDIA_UPLOAD). O Luiz abre o app, confere, escolhe a música e toca em Publicar. Stories não vão para o TikTok.
- Contas e app: `config/tiktok.json` (a Client key é pública; o Client secret fica só no secret `TIKTOK_CLIENT_SECRET`).
- Para conectar uma conta: abrir `https://odontovida-stack.github.io/central-de-postagem/tiktok/conectar.html`, autorizar e colar o código na ação **Conectar TikTok**.
- As autorizações ficam em `dados/tiktok.enc`, trancadas com o secret `TIKTOK_CHAVE`.
- Conta não conectada ou erro: o post não trava; fica marcado "MANUAL" no resultado.
- As imagens são puxadas do GitHub Pages, que precisa estar verificado em **URL properties** no app do TikTok.

## Pinterest do Brazil on a Budget (12/11/2026)

`python gerador/pinterest.py` gera `pinterest/pins/*.jpg` (1000x1500) e `pinterest/pins.csv`, no formato de **Criar Pins em massa** do Pinterest: título, imagem (link do GitHub Pages), quadro, descrição com crédito da foto, link de venda (Payhip em inglês, Hotmart em espanhol), data de publicação (1 por dia, 10h de Brasília) e palavras-chave. O Luiz sobe o CSV uma vez em Pinterest → Criar → Criar Pins em massa (ou "Upload em massa"). Quadros: Rio de Janeiro Travel, Iguazu Falls Travel, Brazil Beaches, Brazil Travel Guides, Viajar a Río de Janeiro, Cataratas del Iguazú, Playas de Brasil, Guías de viaje Brasil. Não usamos a API do Pinterest: o acesso de teste não deixa os pins públicos e a aprovação demora semanas.

## Vendas da Amazon no painel (12/11/2026)

O painel da Amazon não deixa leitura automática. Uma vez por mês (ou quando quiser), o Luiz baixa o relatório em Associados → Relatórios → Baixar relatórios (CSV ou XLSX, vem num .zip) e manda o arquivo na conversa. Aí roda `python scripts/vendas_amazon.py <arquivo> br` (ou `us` para a Amazon dos EUA): ele soma comissão, vendas geradas, itens e cliques e atualiza a linha da Amazon em `dados/painel/vendas.json`. Só os totais ficam guardados.

## Brasil 23:59: merge automático, 1 post por dia e vídeo do relógio (20/11/2026)

Decidido pelo Luiz em 20/11/2026, porque a página ficou 15 dias sem post enquanto os PRs esperavam merge.

1. **Merge automático do que não mexe no relógio.** O job `merge-automatico-brasil2359` do workflow
   "Conferir post novo" mescla sozinho o PR com título `Brasil 23:59 — ...` quando: a conferência passou,
   o PR só tem pastas `fila/AAAA-MM-DD-brasil2359-*/` e **toda** legenda traz a frase
   "Este post não mexe no relógio." Post que mexe no relógio (post do dia, vídeo do relógio, resumo de
   domingo, ajuste do mês) não leva a frase e continua esperando o merge do Luiz.
2. **1 post por dia.** A tarefa "Brasil 23:59 — formatos fixos da semana" faz um formato por dia, de
   segunda a domingo (sexta: "O número da semana"). Se o dia já tiver post do Brasil 23:59 (fila ou PR
   aberto), ela não faz outro.
3. **Vídeo do relógio.** Toda vez que o relógio anda, a tarefa "Brasil 23:59 — post do dia" também gera um
   Reels de ~8 s com `python gerador/relogio_video.py dados.json fila/AAAA-MM-DD-brasil2359-relogio-video/`
   (dados: `data`, `de` = hora antes, `itens` = [{texto, orgao, delta}], `fonte`). Ele vai no mesmo PR do
   post do dia, para o Luiz aprovar junto. Fontes locais: `npm i @fontsource-variable/archivo @fontsource/jetbrains-mono`.

**Gancho e roteiro (23/11/2026):** os posts do Brasil 23:59 também seguem a seção 12 de `docs/aprendizados-conteudo.md` (gancho com nota mínima 38/50, roteiro que segura até o fim), sem nunca exagerar ou distorcer o dado oficial.

## Brazil on a Budget: 1 post por dia (20/11/2026)

Pedido do Luiz em 20/11/2026 ("precisamos de mais conteúdo no Brazil on a Budget"). A tarefa agendada
"Brazil on a Budget — semana" roda toda sexta e completa os próximos 8 dias sem post do @brazil.onabudget.

- Gerador: `python gerador/bob.py pauta.json [--previa]` (tipos capa, lista, preco, passos; o slide final
  "Comment GUIDE / Comenta GUÍA" entra sozinho). Visual igual ao dos carrosséis de novembro. Fontes locais:
  `npm i @fontsource-variable/bricolage-grotesque @fontsource-variable/instrument-sans`.
- Reels: `python gerador/reel_carrossel.py fila/<carrossel>/ fila/<reel>/` (post.json do reel escrito à parte).
- Rodízio da semana (horário de Brasília): seg 18:30 "What <lugar> really costs" (EN) · ter 14:40 Reel ·
  qua 18:30 "¿Cuánto cuesta <lugar>?" (ES) · qui 18:30 dicas práticas (EN) · sex 14:40 Reel (ES ou EN) ·
  sáb 18:30 evento/estação (Réveillon, Carnaval, verão...) · dom 18:30 "1 coisa, 1 preço" (EN/ES alternado).
- Preços sempre conferidos em fonte oficial ou confiável na semana, com "Prices checked <mês ano>" e a cotação
  do dólar usada. Fotos só do banco (`fotos/banco/`), sem pessoa identificável nem marca:
  **não usar `rio-copacabana`** (aparece a marca de um banco no quiosque).
- Aprovação (decidido pelo Luiz em 20/11/2026): o PR se chama `Posts do dia DD/MM — Brazil on a Budget (semana ...)`, então
  sai sozinho enquanto o modo férias (`config/ferias.json`) estiver ligado. Com o modo férias desligado, ele espera o
  merge do Luiz (atenção: o robô "Posts do dia" da madrugada fecha PR "Posts do dia" de data passada; aprove no mesmo dia).

## Números de cada post e relatório semanal (20/11/2026)

O "nosso Supermetrics", pedido do Luiz em 20/11/2026. Grátis, roda no GitHub Actions com os tokens que já existem.

- **Coleta por post** (`scripts/coletar_posts.py`, todo dia às 6:23 junto com o `metricas.yml`): para cada post publicado pela
  Central, pede à Meta alcance, visualizações, curtidas, comentários, compartilhamentos, salvamentos e interações (Instagram) e
  reações, comentários e compartilhamentos (Facebook: a Meta não dá mais alcance por post na Página). Guarda em `dados/posts.json`
  a leitura de 1, 3 e 7 dias depois de publicar (`fotos.d1/d3/d7`) e a última (`ultimo`), junto com conta, formato, dia, hora,
  idioma e assunto. Posts antigos entram de uma vez, como `d7` (150 por rede por dia; o resto entra no dia seguinte).
  Stories só têm números nas 24 h em que ficam no ar.
- **YouTube**: os vídeos de `dados/painel/youtube_videos.json` entram no mesmo arquivo, com histórico.
- **TikTok**: `python scripts/tiktok.py videos` grava `dados/painel/tiktok_videos.json` (views, curtidas, comentários e
  compartilhamentos de cada vídeo). Precisa da permissão `video.list`: 1) no portal de desenvolvedor do TikTok, adicionar o escopo
  `video.list` no app (Login Kit / Scopes); 2) reconectar cada conta uma vez em
  `https://odontovida-stack.github.io/central-de-postagem/tiktok/conectar.html?videos=1`. Sem isso, o resto funciona normal.
- **Relatório semanal** (`scripts/relatorio_redes.py`, workflow `relatorio.yml`, toda segunda às 8:17): resumo por conta contra a
  semana anterior, os 5 melhores posts, comparação de formato, horário, dia da semana e idioma, e alertas de alcance perto de zero.
  Fica em `dados/relatorios/AAAA-MM-DD.md` e é comentado na issue "📊 Relatório semanal das redes", que avisa o Luiz no celular.
- **Painel**: seção "Melhores posts do período" e alcance médio por formato.

## Radar de preço do e-commerce (20/11/2026)

`scripts/radar_precos.py` (workflow `radar.yml`, todo dia às 8:43) busca no Mercado Livre os concorrentes de cada produto de
`config/radar_precos.json` e comenta na issue "💲 Radar de preço" (aviso no celular) quando um concorrente fica mais barato
que o nosso anúncio ou baixa o preço 5% ou mais. Histórico de 90 dias em `dados/radar_precos.json`.
Para ligar: pôr o link do nosso anúncio em `meu_anuncio`. Se o Mercado Livre pedir login, criar um app em
developers.mercadolivre.com.br e pôr o token no secret `ML_ACCESS_TOKEN`. A Shopee não tem API pública de busca.
## Aprendizados de conteúdo (20/11/2026)

Guia em `docs/aprendizados-conteudo.md`, tirado de 53 prints de posts de alto desempenho mandados pelo Luiz. **Todo robô ou
tarefa que monta post lê esse guia antes**: capa com número, prova no slide 2, um item por slide com número de prova,
CTA de palavra-chave no rodapé de todos os slides, DM com algo grátis e uma pergunta, métrica principal = envios + salvamentos,
revisão semanal PARAR / MANTER / DOBRAR / TESTAR e, no YouTube, a regra de originalidade.

## Duelo: "isto ou aquilo" nas páginas (23/11/2026)

Pedido do Luiz em 23/11/2026: os posts que pedem opinião são os que mais têm interação. O card `duelo` do
`gerador/llshop.py` mostra A vs B, um de cada lado, e o público responde nos comentários (A ou B). Sem foto,
marca, logo ou pôster: só os nomes em texto. No dia seguinte sai o RESULTADO com a porcentagem
(campo `"resultado": {"a": 64, "b": 36}`, contando os comentários A/B do post no Instagram, no Facebook e no TikTok).

```json
{"tipo": "duelo", "sufixo": "duelo", "quando": "...", "pilula": "DUELO", "chamada": "VOCÊ ESCOLHE",
 "pergunta": "Livro ou filme?", "a": {"nome": "Livro", "detalhe": "Ler a história primeiro"},
 "b": {"nome": "Filme", "detalhe": "Ver na tela antes"}, "fonte": "Responda nos comentários",
 "cta": "Comente A ou B", "alt": "...", "legenda": "..."}
```

Calendário (20h, no lugar da pergunta do dia): @tudooqueestreia ter e sex · @jogosnatela qua e sáb ·
@esportesnatela dom · @lancamentosdegames seg e qui · @showsconfirmados ter e sáb. Resultado às 12h do dia seguinte
(sufixo `duelo-resultado`). Nada de política nem bebida.

Os votos são contados pelo workflow "Contar votos dos duelos" (00:11, antes do robô das 00:41), que lê os comentários
do Instagram e do Facebook dos duelos das últimas 48 h e grava `dados/duelos.json` (`a`, `b`, `total`). Vale 1 voto por
pessoa e por rede: "A", "B", 🅰️/🅱️, "letra A", ou o nome da opção. O resultado só sai com pelo menos 5 votos.

### Números das páginas (diagnóstico de 23/11/2026)

A coleta por post está certa: o workflow "Diagnóstico de métricas" (manual, só leitura) confirmou que a própria Meta
devolve 0 seguidores e alcance perto de zero nas contas de Instagram/Facebook das páginas. O crescimento hoje está no
TikTok (@tudooqueestreia: 9 seguidores, 117 curtidas em 23 vídeos).
