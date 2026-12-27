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

## Conferir o IPA exportado

Se houver um arquivo `.ipa` exportado para o TestFlight, confira o próprio pacote antes do envio. A versão e o número no exemplo são fictícios. Use os valores esperados para o pacote exportado.

```sh
python3 -B scripts/check-ios-notification-extension.py 'MaliCode.ipa' --version 1.2.3 --build 42 --reject-firebase-files
```

Use Python 3.9 ou posterior. O verificador lê o IPA em memória sem extrair o aplicativo. Ele exige um único `.app` diretamente em `Payload` e procura o serviço de notificações em `PlugIns` dentro desse app. Arquivos auxiliares como `SwiftSupport` e `Symbols` ficam fora da análise. Valem os mesmos limites do ZIP para entradas repetidas e tamanho de cada `Info.plist`.

Se faltar `Payload`, confira se selecionou o IPA exportado. O ZIP do workflow tem uma estrutura diferente. Renomear a extensão do arquivo não converte um formato no outro. Este comando não assina nem envia o app para a Apple.

## Conferir o nome exibido no iPhone

Use `--display-name MaliCode` para conferir o nome dentro do pacote. A opção funciona com a pasta `.xcarchive`, o ZIP do workflow e o IPA exportado. Por exemplo, para conferir o nome e a ausência dos arquivos conhecidos do Firebase em um IPA local, execute

```sh
python3 -B scripts/check-ios-notification-extension.py 'MaliCode.ipa' \
  --display-name MaliCode --reject-firebase-files
```

A ferramenta compara o valor de `CFBundleDisplayName` no `Info.plist` do app, inclusive maiúsculas, acentos e espaços. Cada tradução direta em `*.lproj/InfoPlist.strings` que define essa chave deve informar o mesmo nome. Uma tradução sem a chave usa o nome principal. Extensões e bibliotecas podem ter nomes próprios.

Use arquivos `InfoPlist.strings` compilados como listas de propriedades binárias ou XML, de até 1 MiB cada. A conferência recusa arquivos ilegíveis, formatos de texto não compilados e links simbólicos nessas traduções. Se o pacote tiver outro formato, confira os dados no Xcode. Sem a opção, a ferramenta mantém a validação anterior.

O resultado cobre os metadados do pacote. Confira também o ícone e o nome na tela inicial de um iPhone de teste. Para verificar os textos dentro do app, use o idioma do aparelho.

## Conferir os arquivos do Firebase antes de distribuir

Para um build candidato do MaliCode, inclua `--reject-firebase-files` na conferência. O exemplo usa valores fictícios. Troque a versão e o número pelos da execução que produziu o ZIP.

```sh
python3 -B scripts/check-ios-notification-extension.py 'MaliCode-unsigned.xcarchive.zip' \
  --version 1.2.3 --build 42 --reject-firebase-files
```

A mesma opção funciona no diretório `.xcarchive` e no IPA exportado. Depois de validar os metadados, a ferramenta examina os nomes dentro do app, inclusive nas extensões. Há duas situações que interrompem a conferência.

- Um arquivo chamado `GoogleService-Info.plist`.
- Um nome que começa por `Firebase` ou `libFirebase` e termina em `.framework`, `.xcframework`, `.bundle`, `.dylib` ou `.a`. A comparação ignora a diferença entre maiúsculas e minúsculas.

O comando indica a categoria encontrada sem mostrar o caminho nem ler o conteúdo desses itens. No ZIP ele consulta a lista de nomes. Na pasta local ele ignora o destino dos links simbólicos. Arquivos de símbolos fora do app ficam fora da conferência.

Se encontrar uma dessas categorias, confira o commit e as dependências do build antes de prosseguir. Mesmo com o resultado limpo, confira o [grafo de pacotes e o alvo iOS](ios-sem-firebase.md). Uma biblioteca ligada estaticamente pode fazer parte do executável sem ter um arquivo próprio. Sem essa opção o comando continua verificando apenas os metadados.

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
