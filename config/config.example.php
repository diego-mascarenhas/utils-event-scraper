<?php
/**
 * Configuración para el envío del boletín de eventos.
 * Copiar a config.php y rellenar valores.
 */

return [
    'database' => [
        'host'     => 'localhost',
        'port'     => 3306,
        'dbname'   => 'eventos_asturias',
        'username' => 'tu_usuario',
        'password' => 'tu_password',
        'charset'  => 'utf8mb4',
    ],
    'email' => [
        'from_address' => 'eventos@tudominio.com',
        'from_name'    => 'Eventos Asturias',
        'subject'      => 'Eventos de negocio y emprendimiento en Asturias - Próximos 15 días',
        // SMTP (recomendado) o 'mail' para mail() de PHP
        'driver'       => 'smtp',
        'smtp' => [
            'host'       => 'smtp.ejemplo.com',
            'port'       => 587,
            'encryption' => 'tls',
            'username'   => '',
            'password'   => '',
        ],
    ],
];
