package com.docflow.config;

import com.docflow.domain.AppUser;
import com.docflow.domain.Category;
import com.docflow.domain.Role;
import com.docflow.repository.CategoryRepository;
import com.docflow.repository.UserRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.security.SecureRandom;
import java.util.Arrays;

/** Primeira inicialização: categorias de exemplo e o usuário administrador. */
@Component
public class DataSeeder implements ApplicationRunner {

    private static final Logger log = LoggerFactory.getLogger(DataSeeder.class);
    private static final String ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";

    private final CategoryRepository categories;
    private final UserRepository users;
    private final PasswordEncoder encoder;
    private final DocFlowProperties props;

    public DataSeeder(CategoryRepository categories, UserRepository users, PasswordEncoder encoder,
                      DocFlowProperties props) {
        this.categories = categories;
        this.users = users;
        this.encoder = encoder;
        this.props = props;
    }

    @Override
    @Transactional
    public void run(ApplicationArguments args) {
        seedCategories();
        seedAdmin();
        if (props.agentKey() == null || props.agentKey().isBlank()) {
            log.warn("DOCFLOW_AGENT_KEY não definida: o motor NÃO conseguirá se conectar (/api/agent/** recusará tudo).");
        }
    }

    private void seedCategories() {
        if (categories.count() > 1) { // só existe GERAL (criada pela migration)
            return;
        }
        add("PRODUCAO", "Ordens de produção, fichas técnicas, lotes", "#7C3AED", 10, false,
                "ORDEM DE PRODUCAO", "O.P.", "OP", "LOTE", "FICHA TECNICA", "CHAO DE FABRICA", "PROGRAMACAO DE PRODUCAO");
        add("FISCAL", "Notas fiscais e documentos tributários", "#F97316", 20, false,
                "NOTA FISCAL", "NF-E", "DANFE", "FATURAMENTO", "CHAVE DE ACESSO", "CNPJ DO EMITENTE",
                "VALOR TOTAL DA NOTA", "BASE DE CALCULO");
        add("LOGISTICA", "Romaneios, conhecimentos de transporte, despachos", "#0EA5E9", 30, false,
                "ROMANEIO", "CONHECIMENTO DE TRANSPORTE", "CONHECIMENTO ELETRONICO", "CT-E", "CTE", "DESPACHO",
                "TRANSPORTADORA", "VOLUME TRANSPORTADO", "PLACA DO VEICULO");
        // RH contém dados pessoais sensíveis (LGPD): restrita por padrão
        add("RH", "Documentos de pessoal (acesso restrito)", "#EC4899", 40, true,
                "ADMISSAO", "DEMISSAO", "HOLERITE", "CONTRACHEQUE", "FOLHA DE PAGAMENTO", "CONTRATO DE TRABALHO",
                "ATESTADO MEDICO", "RESCISAO", "FERIAS", "INSS", "FGTS");
        add("QUALIDADE", "Laudos, certificados e não conformidades", "#10B981", 50, false,
                "LAUDO", "CERTIFICADO DE QUALIDADE", "CERTIFICADO DE ANALISE", "INSPECAO DE QUALIDADE",
                "NAO CONFORMIDADE", "CONTROLE DE QUALIDADE");
        log.info("Categorias de exemplo criadas. Ajuste as palavras-chave no painel (Categorias).");
    }

    private void add(String name, String description, String color, int priority, boolean restricted,
                     String... keywords) {
        Category c = new Category();
        c.setName(name);
        c.setDescription(description);
        c.setColor(color);
        c.setPriority(priority);
        c.setRestricted(restricted);
        c.getKeywords().addAll(Arrays.asList(keywords));
        categories.save(c);
    }

    private void seedAdmin() {
        if (users.count() > 0) {
            return;
        }
        String username = props.admin() != null && props.admin().username() != null
                && !props.admin().username().isBlank() ? props.admin().username().trim().toLowerCase() : "admin";
        String password = props.admin() != null ? props.admin().password() : null;
        boolean generated = password == null || password.isBlank();
        if (generated) {
            password = randomPassword();
        }
        AppUser admin = new AppUser();
        admin.setUsername(username);
        admin.setFullName("Administrador");
        admin.setPasswordHash(encoder.encode(password));
        admin.setRole(Role.ADMIN);
        users.save(admin);
        if (generated) {
            log.warn("""

                    ==================================================================
                      Usuário administrador criado
                        login: {}
                        senha: {}
                      Esta senha NÃO será exibida novamente. Troque-a no primeiro acesso.
                    ==================================================================
                    """, username, password);
        } else {
            log.info("Usuário administrador '{}' criado com a senha definida em DOCFLOW_ADMIN_PASSWORD.", username);
        }
    }

    private static String randomPassword() {
        SecureRandom random = new SecureRandom();
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < 16; i++) {
            sb.append(ALPHABET.charAt(random.nextInt(ALPHABET.length())));
        }
        return sb.toString();
    }
}
