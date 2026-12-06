# Arquivos Word usados como fonte de importação

Coloque nesta pasta os documentos Word das normas que você escolher fornecer ao site.

## Como nomear

O nome do arquivo deve ser exatamente o identificador da norma que aparece em `data/laws.json`, seguido de `.docx`.

Exemplos:

- `fontes-word/constituicao-1988.docx`
- `fontes-word/lei-8213-1991.docx`
- `fontes-word/decreto-1171-1994.docx`

Para descobrir o identificador, abra `data/laws.json` no GitHub e procure a norma. Copie o valor do campo `"id"`.

## O que acontece quando você envia o arquivo

1. Faça o upload do `.docx` nesta pasta, pela página do GitHub, e confirme o commit na branch `main`.
2. O GitHub Actions executará automaticamente o importador.
3. Para aquela norma, o arquivo Word terá prioridade e substituirá a consulta externa. As outras normas continuarão usando suas fontes cadastradas.
4. O importador extrairá os artigos, parágrafos, incisos e alíneas identificáveis, respeitando o recorte de artigos configurado para a norma.
5. O site comparará o novo texto com a captura anterior e registrará diferenças no Radar. Se o arquivo estiver inválido ou faltar artigo obrigatório, a captura anterior será preservada e o erro aparecerá no diagnóstico.

Quando quiser atualizar uma norma, envie uma nova versão com o mesmo nome, substituindo o arquivo anterior.

## Cuidados com o documento

- Envie um arquivo `.docx` com texto selecionável, não um Word que contenha apenas páginas escaneadas como imagens.
- Use um único documento por norma.
- Mantenha os cabeçalhos dos dispositivos no texto, por exemplo: `Art. 1º`, `§ 1º`, `I -` e `a)`.
- O texto precisa conter a identificação da norma (número/ano, quando aplicável) para evitar associar um documento à lei errada.
- O documento pode conter apenas parte dos artigos da norma. O importador guarda os artigos que encontrar e que pertençam ao recorte permitido em `data/laws.json`; por exemplo, um Word da Constituição com os arts. 5º a 17 não precisa conter também os arts. 37 a 204.
- Se uma norma precisar exigir que todos os artigos configurados estejam no Word, isso pode ser ativado individualmente no catálogo com `"word_require_all_articles": true`.
- Arquivos Word enviados por você são usados para importar e comparar versões. Isso **não significa** que o conteúdo tenha sido conferido automaticamente com o Diário Oficial ou que sua vigência esteja confirmada.

Se a norma ainda não estiver cadastrada em `data/laws.json`, ela precisa ser adicionada ao catálogo antes que o arquivo Word possa ser associado a ela.
