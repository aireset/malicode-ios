# Validar o app iOS sem Firebase

O [projeto do app](../ios/OpenCode%20Mobile/OpenCode%20Mobile.xcodeproj/project.pbxproj) usava os produtos de Analytics, Crashlytics, Remote Config, App Check e Messaging mesmo em um checkout sem configuração do Google. A ausência do arquivo impedia a inicialização em Release, mas o Xcode ainda precisava resolver o SDK.

## Comportamento esperado

Em Debug, Lab e Release, o app usa o pacote local OpenCodeKit e o FactoryKit. O alvo exclui `GoogleService-Info.plist` da pasta sincronizada e não tem etapa de envio de símbolos de depuração. Não crie um arquivo de configuração para testar.

| Recurso | O que verificar |
| --- | --- |
| Feedback | A folha de compartilhamento permite escolher o destino ou cancelar. O cliente REST antigo fica apenas no alvo de testes com transporte injetado. |
| Analytics e falhas | A preferência é salva no aparelho. Nenhum valor dela inicia coleta de eventos ou envio de falhas por SDK. O registro de diagnóstico local permanece disponível. |
| Recursos experimentais | Valem os padrões locais e as escolhas do usuário. O app não busca configuração remota. |
| Notificações | O provedor de push fica indisponível mesmo com um endereço de relay. A extensão permanece no projeto. |

O arquivo de propriedades ainda contém chaves inativas do projeto de origem. Os fluxos antigos de distribuição pressupõem serviços externos. Mantenha-os fora desta verificação. Android e Hex Code têm projetos separados.

## Em qualquer sistema com Node.js 22 ou posterior

Na raiz do repositório, confira a lista de dependências, a exclusão do arquivo de configuração e os imports do app.

```sh
node --test scripts/ios-local-services.test.mjs
```

## No macOS com Xcode

O [arquivo de versões](../ios/OpenCode%20Mobile/OpenCode%20Mobile.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved) usa o formato 2 para preservar o Factory 3.5.3 sem reutilizar o identificador de uma resolução anterior. Ao abri-lo no Xcode, confira se a atualização do formato preservou a versão e a revisão do Factory. Nenhuma dependência do Firebase deve reaparecer.

Defina `SIMULATOR_UDID` com o identificador de um simulador de teste. Execute os testes hospedados e gere um produto local de Release em uma pasta nova.

```sh
cd "ios/OpenCode Mobile"
xcodebuild test -project "OpenCode Mobile.xcodeproj" -scheme "OpenCode Mobile" \
  -destination "platform=iOS Simulator,id=${SIMULATOR_UDID}" \
  -only-testing:"OpenCode MobileTests/LocalServicesTests" \
  -only-testing:"OpenCode MobileTests/FirebaseFeedbackRESTSubmitterTests" \
  -only-testing:"OpenCode MobileTests/ProductAnalyticsTests" \
  CODE_SIGNING_ALLOWED=NO

out=$(mktemp -d)
xcodebuild build -project "OpenCode Mobile.xcodeproj" -scheme "OpenCode Mobile" \
  -configuration Release -destination 'generic/platform=iOS Simulator' \
  -derivedDataPath "$out" CODE_SIGNING_ALLOWED=NO
find "$out/Build/Products/Release-iphonesimulator" -name '*.app' -print
find "$out/Build/Products/Release-iphonesimulator" \
  \( -name 'GoogleService-Info.plist' -o -iname 'Firebase*.framework' \) -print
```

Confira se o primeiro `find` localiza o app e se o último não imprime resultados. A inspeção de arquivos complementa a conferência do grafo de pacotes, pois bibliotecas estáticas podem estar dentro do executável. Teste com dados fictícios e cancele a folha de compartilhamento. A verificação termina antes de assinar ou distribuir o app.

Para conferir também o produto do workflow ou um arquivo de dispositivo local, use o [verificador de arquivos do app](ios-verificar-extensao.md) com `--reject-firebase-files`. Ele inclui as extensões e aceita o ZIP sem extrair o aplicativo.
