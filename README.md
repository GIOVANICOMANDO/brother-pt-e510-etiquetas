# Etiquetas Brother PT-E510

Aplicativo local para revisar identificações e gerar um arquivo `.LBX` por trilho a partir de um modelo criado no Brother P-touch Editor.

## Requisitos

- Windows 10 ou 11
- Python 3.10 ou superior, com Tkinter
- Brother P-touch Editor para conferir visualmente e imprimir os arquivos

O programa usa PyMuPDF para extrair texto localmente dos PDFs. Não envia arquivos pela internet. A leitura de texto não é OCR: PDFs digitalizados como imagem podem não produzir texto.

## Instalação e execução

1. Instale Python 3 pelo site oficial e marque a opção para adicionar Python ao PATH.
2. Descompacte a pasta do programa.
3. Abra o Prompt de Comando nessa pasta e execute:

   ```bat
   py -3 -m pip install -r requirements.txt
   ```

4. Inicie com `run.bat` ou execute `py -3 app.py`.
5. Selecione o PDF, o modelo `.LBX` e, se disponível, o TXT.
6. Revise ou preencha as etiquetas, escolha a pasta de saída e marque a confirmação de revisão.
7. Clique em **Gerar etiquetas**. Abra os `.LBX` no P-touch Editor e confira antes de imprimir.

O modelo `.LBX` fornecido está incluído como modelo inicial; você pode selecioná-lo ou escolher outro. O PDF é usado apenas para extrair texto de referência. Possíveis circuitos, fases, potências e trilhos são listados como pistas para revisão; o programa não presume módulos nem cria identificações automaticamente.

## Formato do TXT

Uma linha por etiqueta, com quatro campos separados por `;`:

```text
TRILHO;1
GRANDE;3;GERAL;
ESPACO;4;;
DESC;3;CONDENSADORA VRF;CIRC. AC1
TRILHO;2
DESC;1;BOMBA;CIRC. M1
```

Tipos aceitos: `GRANDE`, `DESC` e `ESPACO`. Os campos vazios no fim da linha devem ser mantidos. Módulos aceitos: 1 a 4.

## Arquivos gerados

Para cada trilho, o programa cria `<QUADRO>_trilho_<N>.lbx` e um relatório `<QUADRO>_relatorio.txt`. O ZIP de cada etiqueta contém `label.xml` e `prop.xml` na raiz. Se algum arquivo já existir, o programa pede confirmação antes de substituí-lo.

As larguras e dimensões são aplicadas conforme as especificações do projeto e a estrutura XML do modelo selecionado. Avisos de largura estimada são incluídos no relatório; sempre confira o resultado no P-touch Editor, pois a medição de texto depende da fonte instalada e do renderizador da Brother.

## Executar testes

Os testes usam o modelo real incluído. Para testar com outro modelo:

```bat
set BROTHER_SAMPLE_LBX=caminho\para\modelo.lbx
py -3 -m unittest discover -s tests -v
```

Sem `BROTHER_SAMPLE_LBX`, os testes de integração do `.LBX` são ignorados.

## Criar executável com PyInstaller

Instale PyInstaller e empacote a aplicação em um ambiente Windows:

```bat
py -3 -m pip install pyinstaller
py -3 -m PyInstaller --onefile --windowed --add-data "modelo_exemplo.lbx;." --name BrotherPTE510 app.py
```

O executável ficará em `dist\BrotherPTE510.exe`. Se o PyMuPDF não for incluído automaticamente pela versão instalada do PyInstaller, use:

```bat
py -3 -m PyInstaller --onefile --windowed --collect-all pymupdf --add-data "modelo_exemplo.lbx;." --name BrotherPTE510 app.py
```

O P-touch Editor não é distribuído com o aplicativo. A abertura dos arquivos nele deve ser validada manualmente antes de imprimir.
