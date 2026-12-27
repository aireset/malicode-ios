# Como conferir a extensão de notificações no arquivo iOS

Este teste cobre parte da [issue #1](https://github.com/aireset/malicode-ios/issues/1). Um arquivo do Xcode pode conter o app com o nome e o identificador esperados e ainda omitir a extensão de notificações. A verificação local de metadados complementa a do app na [PR #2](https://github.com/aireset/malicode-ios/pull/2).

## Ensaiar sem um Mac

Na raiz do repositório, use Python 3 com a biblioteca padrão.

```sh
python3 -B scripts/test_ios_notification_extension.py -v
```

O [teste](../scripts/test_ios_notification_extension.py) cria diretórios temporários com dados fictícios. Há casos com nomes que contêm espaços, arquivos XML e binários, outra extensão válida, dois serviços de notificações, versão divergente, dados ausentes, arquivo corrompido e links simbólicos. O teste confirma que os arquivos originais continuam intactos.

## Examinar o ZIP do workflow

O [workflow do fork](../.github/workflows/malicode-ios-archive.yml) prepara um ZIP sem assinatura. Use o arquivo interno chamado `MaliCode-unsigned.xcarchive.zip` da execução de teste. Se o download veio em outro ZIP, abra apenas esse invólucro para obter o arquivo interno. Mantenha o `.xcarchive` compactado.

Com Python 3.9 ou posterior, indique o caminho do ZIP. Substitua a versão e o número de execução fictícios pelos valores do build que você quer conferir.

```sh
python3 -B scripts/check-ios-notification-extension.py 'MaliCode-unsigned.xcarchive.zip' --version 1.2.3 --build 42
```

O ZIP deve conter um único diretório `.xcarchive` na raiz. A ferramenta recusa entradas com nomes repetidos e limita cada `Info.plist` lido no ZIP a 1 MiB. Ela lê os metadados do app e das extensões em memória. Nenhum executável é aberto ou extraído. Confira o commit da execução separadamente para saber que revisão produziu o arquivo.

## Examinar uma pasta local de teste

Se o build do fork já estiver descompactado, informe o diretório `.xcarchive`. Os campos conferidos são os mesmos nos dois formatos.

```sh
python3 -B scripts/check-ios-notification-extension.py 'MaliCode.xcarchive'
```

Para também comparar os valores com o build solicitado, informe a versão e o número da execução. No exemplo abaixo, substitua os dois valores fictícios pelos do ensaio.

```sh
python3 -B scripts/check-ios-notification-extension.py 'MaliCode.xcarchive' --version 1.2.3 --build 42
```

## Interpretar o resultado

O [verificador](../scripts/check-ios-notification-extension.py) procura um único `.app` em `Products/Applications`. Em `PlugIns`, procura um único `.appex` cujo `NSExtensionPointIdentifier` seja `com.apple.usernotifications.service`. Uma extensão de outro tipo pode coexistir.

| Campo | Resultado esperado |
| --- | --- |
| Identificador do app | `br.com.grupomali.malicode`, conforme o projeto da PR #2 |
| Identificador da extensão | Mesmo identificador do app seguido de `.NotificationService` |
| `CFBundleShortVersionString` | Três números separados por pontos, iguais nos dois pacotes |
| `CFBundleVersion` | Número da execução em texto, igual nos dois pacotes |

O argumento `--app-id com.example.demo` permite ensaiar com outro identificador em arquivos fictícios. O sufixo da extensão permanece obrigatório.

O código de saída zero indica que os metadados conferem. Se a verificação falhar, confira a etapa de incorporação da extensão, os identificadores e os valores de `MARKETING_VERSION` e `CURRENT_PROJECT_VERSION` dos dois alvos. Corrija o projeto ou a configuração do build e gere outro arquivo de teste. Alterar o pacote pronto pode invalidar a assinatura.

A ferramenta usa apenas o ZIP ou diretório local informado. Não acessa a rede, credenciais, perfis, dispositivos ou serviços da Apple. O resultado não atesta assinatura, direitos de acesso, funcionamento das notificações ou disponibilidade no TestFlight. Essas verificações continuam separadas.
