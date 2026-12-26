# Testar o pareamento do MaliCode no iOS

## Contrato com o servidor V2

Tenha Node.js 22 ou mais recente, o Bun indicado pelo projeto MaliCode no PATH e uma cópia local confiável do servidor com as dependências instaladas. Na raiz deste projeto, passe o diretório do servidor como argumento.

```sh
node scripts/scenario-harness/check-pairing.mjs ../MaliCode
```

O comando inicia a CLI desse diretório com um perfil temporário e uma porta local dinâmica. Ele verifica a senha em `/api/info`, pede um código em `/api/pair` e solicita JSON em `/auth/connect/<code>`. O segundo resgate deve devolver HTTP 401. Tanto o token recebido quanto a senha inicial devem permitir a consulta seguinte. O processo encerra o servidor e remove o perfil de teste ao terminar.

O comando não usa o aplicativo, o servidor pessoal, um provedor de modelos ou credenciais do usuário. Para um erro de inicialização, confirme a versão do Bun e as dependências da CLI. Não anexe códigos, links de conexão ou registros brutos ao PR.

## Cliente nativo

Em macOS, selecione um simulador disponível no Xcode e execute os testes do esquema OpenCode Mobile. Para rodar pelo terminal, defina `SIMULATOR_UDID` com o identificador do simulador.

```sh
cd "ios/OpenCode Mobile"
xcodebuild test -project "OpenCode Mobile.xcodeproj" -scheme "OpenCode Mobile" \
  -destination "platform=iOS Simulator,id=${SIMULATOR_UDID}" \
  -only-testing:"OpenCode MobileTests/PairingCodeRedeemerTests" \
  -only-testing:"OpenCode MobileTests/PairingQRPayloadTests" \
  -only-testing:"OpenCode MobileTests/ConnectionSetupViewModelTests"
```

Confira no resultado que as três suítes executaram. A primeira usa respostas locais para testar o link, o pedido JSON, o uso do token no cliente e as respostas inválidas ou expiradas. As outras cobrem a leitura do QR e o formulário de conexão.

## Validação em dispositivo

Em um build interno já autorizado, use um perfil de teste vazio e um servidor de teste acessível por transporte confiável. Gere um código novo, conecte o iPhone pelo link e confira a lista de sessões de teste. Em outro perfil de teste, confirme o acesso por usuário e senha. Registre apenas a versão do build e os resultados. A validação do protocolo e os testes em simulador não comprovam distribuição pelo TestFlight.
