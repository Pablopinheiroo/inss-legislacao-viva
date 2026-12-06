# Lei Seca INSS

Biblioteca gratuita para ler, estudar e memorizar trechos de legislação por meio de documentos Word enviados ao próprio repositório.

**O site não consulta o Planalto, Câmara, Senado, INSS ou outras fontes externas. Não monitora alterações legislativas e não verifica automaticamente se um texto continua vigente.** O conteúdo é atualizado somente quando um novo arquivo Word é enviado pelo usuário.

Site: https://pablopinheiroo.github.io/inss-legislacao-viva/

## Pastas para os documentos

Envie os arquivos .docx para uma destas três pastas:

| Pasta | Matéria | Documento inicial |
|---|---|---|
| Constitucional/ | Direito Constitucional | art_5ao17.docx e Art_37ao41.docx |
| Administrativo/ | Direito Administrativo | Reservada para leis e normas próprias da matéria |
| Previdenciario/ | Direito Previdenciário | Reservada para os próximos documentos |

Os dois documentos iniciais ficam em `Constitucional/` e são tratados como materiais separados da mesma matéria: arts. 5º a 17 (direitos e garantias fundamentais) e arts. 37 a 41 (Administração Pública). O edital INSS de 2022 coloca expressamente os arts. 37 a 41 dentro de **Noções de Direito Constitucional**, no item 14.2.2. A pasta `Administrativo/` continua disponível para outros atos cobrados em Noções de Direito Administrativo.

## Como enviar ou substituir um Word

1. Abra a pasta correspondente no GitHub.
2. Clique em **Add file** e depois em **Upload files**.
3. Selecione o documento .docx com o nome indicado.
4. Confirme o envio em **Commit changes**, na branch main.

O envio inicia o workflow **Importar documentos Word**. Ele lê os arquivos das três pastas, extrai os artigos e atualiza os dados usados pelo leitor e pelos jogos. Depois, o GitHub Pages publica os dados novos.

Para atualizar um material, envie novamente o Word com o mesmo caminho e nome, substituindo o arquivo anterior. Não é necessário executar uma verificação manual.

## O que é importado

O importador tenta preservar a divisão de artigos, parágrafos, incisos e alíneas reconhecíveis no texto do Word. Nos dois documentos iniciais, ele exige que todos os artigos do recorte previsto estejam presentes:

- Constituição: arts. 5º a 17.
- Constituição: arts. 37 a 41.

Se o arquivo estiver corrompido ou faltar algum artigo obrigatório, a importação falha e os dados publicados anteriormente são preservados.

Os bancos de questões antigos foram arquivados em data/bancos-base/. O importador só reativa uma questão quando o artigo correspondente está presente no Word e os trechos de fundamento usados pelo item continuam localizados no texto importado. Questões incompatíveis ou relativas a outros artigos permanecem fora dos jogos ativos.

## Recursos de estudo

A biblioteca permite abrir os artigos, pesquisar trechos, avançar e voltar entre dispositivos, favoritar, marcar como estudado ou difícil e criar cartões de memorização.

Os modos de treino são alimentados pelos bancos ativos associados aos artigos importados, incluindo Certo ou Errado, Completar Lei Seca, Encontre o erro, Descubra o artigo, Várias afirmações, Memorização ativa e Simulados. O modo **Antes e depois** foi desativado porque não haverá monitoramento de versões legislativas.

O progresso pessoal é salvo no navegador usado. Ele não é sincronizado automaticamente entre dispositivos. Use **Backup e segurança dos dados** para exportar e importar uma cópia do progresso.

## Limite jurídico importante

O Word é a fonte de conteúdo escolhida para este projeto, não uma confirmação de vigência. O sistema não confere o arquivo com o Diário Oficial, não identifica alterações legislativas posteriores e não avisa quando uma norma muda. Antes de usar o texto como referência jurídica atual, você deverá conferir e substituir manualmente o Word quando necessário.

## Estrutura técnica

- Administrativo/, Constitucional/, Previdenciario/: arquivos Word fornecidos pelo usuário.
- scripts/importar_word.py: extrai e estrutura os documentos Word.
- data/snapshots/: artigos importados para o leitor e para os jogos.
- data/laws.json: catálogo dos documentos enviados.
- data/legislacao.json: manifesto das importações, sem histórico de alterações legais.
- data/bancos-base/: cópias dos bancos anteriores para reaproveitamento futuro.
- Os quatro arquivos JSON de jogos em data/: bancos ativos dos exercícios.
- .github/workflows/importar-word.yml: executa a importação após o envio de um .docx.

## Publicar o site

O GitHub Pages deve estar configurado em **Settings → Pages → Deploy from a branch**, branch main, pasta /(root).

## Execução local opcional

Requer Python 3.11 ou superior. Instale as dependências com:

    python -m pip install -r requirements.txt

Execute a importação:

    python scripts/importar_word.py

## Licença

MIT.
