---
title: Dark Studio
emoji: 🎬
colorFrom: red
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
---

# Dark Studio: criador de vídeos dark pelo celular

Plataforma para criar vídeos dark (roteiro, narração, imagens, legendas, miniatura e textos para o YouTube) usando só o navegador do celular. Ela roda num servidor gratuito na nuvem. Você não precisa de computador, terminal nem instalar nada no celular.

## Antes de começar

Você vai precisar de:
- O celular Samsung Galaxy M14 5G com o app **Chrome** (já vem instalado).
- Conexão com a internet.
- Os 8 arquivos desta pasta, baixados no celular (eles chegam na pasta **Downloads**).

Os nomes dos botões podem mudar um pouco com o tempo. Se não encontrar um botão, procure pelo ícone ou use a busca do próprio site.

---

## Passo 1: criar conta no Hugging Face (gratuito)

1. No Chrome, abra **huggingface.co**.
2. Toque em **Sign Up** (Criar conta).
3. Preencha e-mail, usuário e senha, e confirme o e-mail pelo app de e-mail do celular.

## Passo 2: criar o "Space" (o endereço do seu app)

1. Já logado, abra **huggingface.co/new-space**.
2. Em **Space name**, digite `dark-studio`.
3. Em **License**, escolha `mit`, ou deixe como está.
4. Em **Select the Space SDK**, toque em **Docker** e depois em **Blank** (em branco).
5. Em **Space hardware**, deixe **CPU basic · Free**.
6. Em **Visibility**, escolha **Public**. A senha que você vai criar no passo 4 protege o acesso.
7. Toque em **Create Space**.

## Passo 3: enviar os arquivos do celular

1. Na página do seu Space, toque na aba **Files**.
2. Toque em **Add file** e depois em **Upload files**.
3. Toque em **Escolher arquivos** (ou similar) e selecione os 8 arquivos da pasta Downloads:
   `Dockerfile`, `README.md`, `requirements.txt`, `server.py`, `dark_studio.py`, `seo.py`, `stock.py`, `index.html`.
4. Se o `README.md` ou o `Dockerfile` já existirem no Space, o novo substitui o antigo. Isso é o esperado.
5. Toque em **Commit changes** (ou **Upload**) para salvar.

> **Atenção:** se o arquivo chegou como `Dockerfile.txt`, renomeie na aba Files (toque no arquivo, depois em **Rename**) para `Dockerfile`, sem `.txt`.

## Passo 4: criar a senha de acesso (obrigatório)

Como o endereço fica público, a senha impede que outras pessoas usem seus créditos de processamento.

1. Na página do Space, toque em **Settings** (Configurações).
2. Role até **Variables and secrets** e toque em **New secret**.
3. Em **Name**, digite exatamente `ACCESS_PASSWORD`.
4. Em **Value**, digite a senha que você quer usar (anote-a em um lugar seguro).
5. Toque em **Save**.

## Passo 5: esperar o app ficar pronto

1. Volte à aba **App** do Space.
2. A primeira construção leva de 5 a 15 minutos. Enquanto isso aparece **Building**. Quando mudar para **Running**, está pronto.
3. Se aparecer **Build error**, abra a aba **Logs**, tire uma foto da mensagem em vermelho e me envie na conversa.

## Passo 6: abrir no Chrome e instalar como app

1. Abra o Chrome e digite o endereço do seu app, no formato `https://SEU-USUARIO-dark-studio.hf.space`. O endereço exato aparece no topo da página do Space, no botão **Embed this Space** ou em **Settings**.
2. Vai aparecer uma janela pedindo **usuário** e **senha**. Digite qualquer nome no usuário, a senha do passo 4, e toque em **Entrar**. Você só precisa fazer isso uma vez por aparelho.
3. Para ter um ícone na tela inicial: toque nos **três pontinhos** (⋮) no canto superior direito do Chrome, depois em **Adicionar à tela inicial** e em **Adicionar**.

Agora o Dark Studio abre como um app, com ícone próprio.

## Passo 7 (opcional, recomendado): IA gratuita para roteiros melhores

Sem essa etapa, o roteiro sai genérico (é um modelo-base). Com ela, a IA escreve o texto de cada seção.

1. No Chrome, abra **console.groq.com** e crie uma conta gratuita.
2. No menu, toque em **API Keys** e depois em **Create API Key**. Copie a chave.
3. Volte ao seu Space: **Settings** → **Variables and secrets** → **New secret**, e cadastre três itens:
   - Nome `LLM_BASE_URL`, valor `https://api.groq.com/openai/v1`
   - Nome `LLM_API_KEY`, valor: a chave que você copiou
   - Nome `LLM_MODEL`, valor `llama-3.1-8b-instant` (se esse nome não funcionar mais, veja os modelos disponíveis na página do Groq)
4. Salve. O app reinicia sozinho. Na tela **Configurações** do Dark Studio, a linha "IA na nuvem" deve aparecer como **Configurada**.

A chave fica guardada em segredo no servidor, não aparece no site nem no código.

---

## Como criar um vídeo

1. Abra o Dark Studio no Chrome (ou pelo ícone da tela inicial) e digite a senha, se pedir.
2. Toque em **Novo vídeo**.
3. Escreva o tema, por exemplo: `O farol abandonado no Atlântico Norte`.
4. Escolha o nicho e o formato: **Horizontal 16:9** para YouTube comum, ou **Vertical 9:16** para Shorts.
5. Escolha o tipo de imagem: **Imagens reais (banco gratuito)** busca fotos livres na Wikimedia Commons; **Cenas geradas** usa só o fundo escuro com o título.
6. Escolha o **volume da trilha dark** (padrão 15%; use 0% para vídeo sem música).
7. Escolha o modo:
   - **Automático**: o vídeo fica pronto sem interrupção.
   - **Manual**: você revisa o roteiro (pode editar os textos) e depois ouve a narração antes da montagem final. Recomendado para o primeiro vídeo.
8. Toque em **Criar e iniciar produção** e acompanhe a barra de progresso.
9. Quando aparecer **Pronto**, toque em **Baixar vídeo MP4**. O arquivo vai para a pasta **Downloads** do celular.
10. Role até **Publicação no YouTube** para ver e editar o título, a descrição, as tags e a miniatura. Use **Copiar título e descrição** para colar no YouTube.

Dica: faça um primeiro teste com um tema curto e formato 9:16. Assim você descobre o tempo de produção antes de criar vídeos longos.

---

## Limites e cuidados (leia)

- **Os vídeos não ficam guardados para sempre.** No plano gratuito, o servidor não tem disco permanente. Se ele for reiniciado (o que acontece de tempos em tempos e depois de atualizações), os projetos somem. **Baixe o MP4 logo depois de pronto.**
- **Repouso:** quando fica sem uso por um tempo, o Space "dorme". A próxima abertura pode demorar alguns minutos para voltar.
- **Tempo de produção:** o servidor gratuito é modesto. Um vídeo curto leva alguns minutos; vídeos longos levam mais. A tela mostra o andamento e você pode cancelar a qualquer momento.
- **Narração:** usa o serviço gratuito de voz do Google. Ele precisa de internet e pode ficar instável se for usado demais.
- **Imagens reais:** vêm da Wikimedia Commons, sem chave de API. O app usa só fotos com licença livre para uso comercial (CC0, domínio público, CC BY e CC BY-SA) e recusa licenças NC (não comercial) e ND (sem derivados). A busca é pelo tema, então nem sempre a foto fica perfeita; revise antes de publicar. Se a busca falhar, o app usa as cenas geradas automaticamente.
- **Créditos:** na página de cada projeto aparece a lista de créditos (autor, licença e link da foto original). Inclua essas informações na descrição do vídeo.
- **Transições:** as cenas trocam por fade pelo preto (0,6 s).
- **Voz:** há uma única voz (Google). Escolher entre várias vozes ainda não está disponível.
- **Trilha:** é uma trilha ambiente sintetizada pelo próprio app, sem música de terceiros, então não há risco de direitos autorais. Ela baixa automaticamente quando a narração fala.
- **Direitos autorais:** os textos e as miniaturas são gerados pelo app. Se usar a IA do Groq, confira os termos de uso dela. Antes de publicar, revise o conteúdo e confirme os fatos.
- **Segurança:** não compartilhe a senha de acesso nem a chave da IA. Se achar que vazaram, troque o valor na aba Settings do Space.

## Problemas comuns

- **A página pede senha e não aceita:** confira se digitou a mesma senha do Passo 4. Para trocar, edite o secret `ACCESS_PASSWORD` em Settings.
- **Aparece "Building" por muito tempo:** espere até 15 minutos na primeira vez. Se parar em erro, veja a aba Logs.
- **"IA indisponível" nos logs:** a chave do Groq está errada ou o nome do modelo mudou. O app continua funcionando com o roteiro-base.
- **O vídeo travou em uma etapa:** toque em **Cancelar produção** e depois em **Tentar novamente**.

---

## Notas técnicas (para quem quiser entender)

- Servidor: FastAPI (Python), com FFmpeg para montar o vídeo, gTTS para narração e Pillow para imagens e miniaturas.
- O app é uma página web responsiva com manifest, então pode ser instalada na tela inicial do Android.
- Roteiro: usa o Groq (ou outra API compatível com OpenAI) se a chave estiver configurada; caso contrário, usa um roteiro-base.
- Imagens: Wikimedia Commons (API pública), filtro de licença em `stock.py`, escurecidas e recortadas no formato da cena. Créditos em `creditos.json`.
- Trilha: sintetizada com FFmpeg (`aevalsrc`), misturada com sidechain (ducking) sob a narração.
- Tudo que o app gera fica na pasta de dados do servidor (`DARK_STUDIO_HOME`). Ao rodar no próprio computador, o comportamento é o mesmo, mas esse não é o caminho recomendado para você.
