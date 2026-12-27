# Preservar o ícone MaliCode no iPhone · [#1](https://github.com/aireset/malicode-ios/issues/1)

O comando `npm run app-icon:sync` substituía a marca do iPhone pela arte original do OpenCode Mobile. Agora ele atualiza apenas os recursos do Android. O catálogo do iOS e a camada do Icon Composer continuam sob o controle do projeto MaliCode.

A [documentação dos ícones](../docs/design-system/app-icon.md#ios-appearance-variants-launcher) identifica os arquivos usados pelo iPhone. Para conferir, execute `node --test scripts/sync-app-icon.test.mjs` com as dependências do projeto e o `rsvg-convert` instalado. Os dois testes devem passar.

Na reprodução isolada, os cinco arquivos do iOS permaneceram idênticos após a sincronização. Os 18 arquivos Android gerados coincidiram com os da versão anterior. A aparência do ícone na tela inicial ainda precisa de validação em aparelho.
