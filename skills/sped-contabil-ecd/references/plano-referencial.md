# De-para com o plano de contas referencial

O I051 liga cada conta analítica da empresa a uma conta do plano da Receita. O mapeamento é facultativo na ECD (deixe `cod_plan_ref` vazio), mas a ECF vai precisar dele. Fazer aqui evita refazer lá.

## De onde vem a tabela
Ela não acompanha esta skill porque muda de ano para ano. Peça ao usuário uma destas:
1. a ECD ou ECF do ano anterior (`aproveitar` já carrega os códigos);
2. a tabela oficial, no portal do SPED (página da ECF, tabelas dinâmicas e planos referenciais) ou na pasta de tabelas do PGE instalado.

## Como mapear
1. Carregue a tabela e separe só as contas referenciais analíticas válidas no ano.
2. Liste apenas as contas da empresa ainda sem código. Com `--so-movimentadas`, só as que têm saldo ou movimento importam.
3. Proponha por código do ramo e nome, respeitando a natureza: ativo com ativo, passivo com passivo, PL com PL, resultado com resultado.
4. Entregue o de-para em planilha: conta, nome, referencial proposta, nome da referencial, confiança (alta, média, baixa) e motivo. Deixe em branco o que não souber.
5. Só grave em `contas.cod_ref` depois do aceite do contador. Aceite "tudo que for alta" vale só para as de confiança alta.

Atenção às contas que enganam pelo nome: "Adiantamentos" (a fornecedores é ativo, de clientes é passivo), "Provisões", "Mútuos" (parte relacionada), "Tributos" (a recuperar ou a recolher) e "Outros".
