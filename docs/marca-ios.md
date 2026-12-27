# Conferir o nome do MaliCode no iPhone

O nome do app é **MaliCode**. O texto de apresentação mantém o aviso de que este cliente é independente e o nome do protocolo do servidor. Os [créditos do projeto original](../NOTICE) continuam disponíveis.

## Conferência local

Na raiz do repositório, com as dependências do Node instaladas, rode os comandos abaixo.

```sh
node --test scripts/ios-branding.test.mjs
node scripts/check-string-keys.mjs
node scripts/check-translations.mjs
```

O [teste de marca](../scripts/ios-branding.test.mjs) lê os catálogos usados pelo iOS. Ele verifica a apresentação, o texto da conexão, a tela de privacidade, o rótulo acessível de bloqueio e a solicitação de desbloqueio. Também compara o texto em inglês das cinco permissões do sistema com o valor correspondente no [plist do aplicativo](../ios/OpenCode%20Mobile/OpenCode%20Mobile/AppTransportSecurity.plist).

## Conferência em simulador ou aparelho de teste

Use uma instalação nova, sem contas e sem histórico. Confira ao menos o português e o inglês.

1. Confira o nome e o ícone na tela de Início. Abra o app e leia o aviso de cliente independente. Verifique o nome **MaliCode** no texto de apresentação e na introdução à conexão.
2. Abra o leitor de QR apenas até a solicitação da câmera. Confira o nome e cancele. Não é preciso apontar a câmera para um código real.
3. Em um dispositivo de teste compatível com bloqueio, confira a tela de privacidade no seletor de apps, o anúncio do VoiceOver e a mensagem de desbloqueio. Use autenticação simulada quando disponível.

O teste de catálogo também cobre Face ID, microfone, reconhecimento de fala e gravação de imagens na biblioteca. A alteração é de texto. Os momentos em que o aplicativo pede permissão permanecem iguais. A validação visual e a [conferência do arquivo de distribuição](ios-verificar-extensao.md) são etapas separadas.
