<?php
/**
 * Envía por email los eventos de los próximos 15 días.
 * Ejecutar cada semana tras el scraper (p. ej. jueves 17:00).
 */

declare(strict_types=1);

$configPath = dirname(__DIR__) . '/config/config.php';
if (!is_file($configPath)) {
    fwrite(STDERR, "Crea config/config.php a partir de config/config.example.php\n");
    exit(1);
}

$config = require $configPath;
$dbConfig = $config['database'] ?? [];
$emailConfig = $config['email'] ?? [];

$hoy = new DateTimeImmutable('today');
$fin15 = $hoy->modify('+15 days');
$tituloSemana = sprintf(
    'Eventos de los próximos 15 días (del %s al %s).',
    $hoy->format('d/m/Y'),
    $fin15->format('d/m/Y')
);

$driver = $dbConfig['driver'] ?? 'sqlite';
if ($driver === 'sqlite') {
    $path = $dbConfig['path'] ?? dirname(__DIR__) . DIRECTORY_SEPARATOR . 'data' . DIRECTORY_SEPARATOR . 'eventos.db';
    $dsn = 'sqlite:' . $path;
    $sql = "
        SELECT e.titulo, e.descripcion, e.fecha_evento, e.fecha_fin_evento, e.url_evento, e.lugar, e.hora_evento, f.nombre AS fuente
        FROM eventos e
        JOIN fuentes f ON f.id = e.id_fuente
        WHERE e.fecha_evento IS NOT NULL
          AND date(e.fecha_evento) >= date(?)
          AND date(e.fecha_evento) <= date(?)
        ORDER BY e.fecha_evento ASC, f.nombre ASC, e.titulo
    ";
    $sqlParams = [$hoy->format('Y-m-d'), $fin15->format('Y-m-d')];
} else {
    $dsn = sprintf(
        'mysql:host=%s;port=%s;dbname=%s;charset=%s',
        $dbConfig['host'] ?? 'localhost',
        $dbConfig['port'] ?? 3306,
        $dbConfig['dbname'] ?? 'eventos_asturias',
        $dbConfig['charset'] ?? 'utf8mb4'
    );
    $sql = "
        SELECT e.titulo, e.descripcion, e.fecha_evento, e.fecha_fin_evento, e.url_evento, e.lugar, e.hora_evento, f.nombre AS fuente
        FROM eventos e
        JOIN fuentes f ON f.id = e.id_fuente
        WHERE e.fecha_evento IS NOT NULL
          AND e.fecha_evento BETWEEN ? AND ?
        ORDER BY e.fecha_evento ASC, f.nombre ASC, e.titulo
    ";
    $sqlParams = [$hoy->format('Y-m-d'), $fin15->format('Y-m-d')];
}

try {
    $pdo = new PDO(
        $dsn,
        $driver === 'sqlite' ? '' : ($dbConfig['username'] ?? ''),
        $driver === 'sqlite' ? '' : ($dbConfig['password'] ?? ''),
        [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        ]
    );
} catch (PDOException $e) {
    fwrite(STDERR, "Error BD: " . $e->getMessage() . "\n");
    exit(1);
}
$stmt = $pdo->prepare($sql);
$stmt->execute($sqlParams);
$eventos = $stmt->fetchAll(PDO::FETCH_ASSOC);
$eventos = deduplicateEventos($eventos);

// Destinatarios
$stmt = $pdo->query("SELECT email FROM destinatarios WHERE activo = 1");
$destinatarios = $stmt->fetchAll(PDO::FETCH_COLUMN);

if (empty($destinatarios)) {
    fwrite(STDERR, "No hay destinatarios activos en la tabla destinatarios.\n");
    exit(0);
}

$fromAddress = str_replace(["\r", "\n"], '', trim($emailConfig['from_address'] ?? 'noreply@localhost'));
$fromName    = str_replace(["\r", "\n"], '', trim($emailConfig['from_name'] ?? 'Eventos Asturias'));
$subject = str_replace(["\r", "\n"], '', trim($emailConfig['subject'] ?? 'Eventos de negocio y emprendimiento en Asturias - Próximos 15 días'));

$html = buildHtmlNewsletter($eventos, $tituloSemana);
$text = buildTextNewsletter($eventos, $tituloSemana);

$headers = [
    'MIME-Version: 1.0',
    'Content-Type: text/html; charset=UTF-8',
    'From: ' . mb_encode_mimeheader($fromName, 'UTF-8', 'Q') . ' <' . $fromAddress . '>',
];

$ok = 0;
foreach ($destinatarios as $to) {
    if (@mail($to, $subject, $html, implode("\r\n", $headers))) {
        $ok++;
    }
}

// Registrar envío
$pdo->prepare("INSERT INTO envios_realizados (eventos_incluidos, destinatarios) VALUES (?, ?)")
    ->execute([count($eventos), $ok]);

echo "Enviado a $ok destinatarios. Eventos próximos 15 días: " . count($eventos) . ".\n";

function formatFecha(?string $fecha): string {
    if ($fecha === null || $fecha === '') {
        return 'Fecha por confirmar';
    }
    $d = new DateTime($fecha);
    return $d->format('d/m/Y');
}

function formatFechaHora(?string $fecha, ?string $horaEvento): string {
    $f = formatFecha($fecha);
    $h = $horaEvento !== null ? trim($horaEvento) : '';
    return $h !== '' ? $f . ', ' . $h : $f;
}

function cleanTitleForDisplay(string $titulo): string {
    $s = trim($titulo);
    if ($s === '') {
        return $titulo;
    }
    $s = preg_replace('/^\s*\d{1,2}\/\d{1,2}\/\d{2,4}\s*[·\-–]\s*/u', '', $s);
    $s = preg_replace('/^\s*\d{1,2}\s+(?:de\s+)?(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)(?:\s+de\s+\d{2,4})?\s*[-–:]?\s*/iu', '', $s);
    $s = preg_replace('/^(?:Proximos\s+eventos\s+Agenda\s+completa\s*)?(?:\d{1,2}\s+(?:de\s+)?(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)\s*)?/iu', '', $s);
    $s = preg_replace('/\s+Fecha:\s*\d{1,2}\/\d{1,2}\/\d{2,4}\s*$/iu', '', $s);
    // Quitar "Proximos eventos Agenda completa 19 febrero" en cualquier parte del título
    $s = preg_replace('/\s*Proximos\s+eventos\s+Agenda\s+completa\s*(\d{1,2}\s+(?:de\s+)?(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)\s*)?/iu', ' ', $s);
    $s = preg_replace('/\s+\d{1,2}-\d{1,2}-\d{2,4}\s*$/u', '', $s);
    $s = preg_replace('/\s+/', ' ', trim($s));
    return $s !== '' ? $s : trim($titulo);
}

function normalizeTitleForDedup(string $titulo): string {
    return mb_substr(mb_strtolower(preg_replace('/\s+/', ' ', trim(cleanTitleForDisplay($titulo)))), 0, 80);
}

function cleanDescriptionSnippet(?string $desc, string $titulo, int $maxLen = 180): ?string {
    if ($desc === null || trim($desc) === '') {
        return null;
    }
    $d = trim($desc);
    if (preg_match('/Buscador\s+de\s+agenda|Filtros\s+Texto\s+Libre|Ano\s+--\s+\d{4}|Mes\s+--\s+/iu', $d)) {
        return null;
    }
    if (preg_match('/^Resultados:\s*\d+\s*PROXIMOS/iu', $d)) {
        return null;
    }
    if (mb_strpos($d, 'Proximos eventos') !== false && mb_strpos($d, 'Agenda completa') !== false) {
        return null;
    }
    if (preg_match_all('/\d{1,2}\s+(?:de\s+)?(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)/iu', $d) >= 2) {
        return null;
    }
    $d = preg_replace('/^\s*\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}\s+/u', '', $d);
    $tituloShort = mb_substr($titulo, 0, 60);
    if ($tituloShort !== '' && mb_strpos($d, $tituloShort) === 0) {
        $d = trim(mb_substr($d, mb_strlen($tituloShort)));
        $d = ltrim($d, ".-: \t");
    }
    if (mb_strlen($d) > $maxLen) {
        $d = mb_substr($d, 0, $maxLen) . '…';
    }
    $d = preg_replace('/\s+/', ' ', trim($d));
    return mb_strlen($d) >= 15 ? $d : null;
}

function deduplicateEventos(array $eventos): array {
    $seenUrl = [];
    $seenTitle = [];
    $out = [];
    foreach ($eventos as $e) {
        $url = trim($e['url_evento'] ?? '');
        $fecha = isset($e['fecha_evento']) ? substr((string) $e['fecha_evento'], 0, 10) : '';
        $tituloNorm = normalizeTitleForDedup($e['titulo'] ?? '');
        $keyUrl = ($url !== '' ? $url : $tituloNorm) . '|' . $fecha;
        $keyTitle = $tituloNorm . '|' . $fecha;
        if (isset($seenUrl[$keyUrl]) || isset($seenTitle[$keyTitle])) {
            continue;
        }
        $seenUrl[$keyUrl] = true;
        $seenTitle[$keyTitle] = true;
        $out[] = $e;
    }
    return $out;
}

/** Un emoji fijo por fuente (organización): Oviedo uno, La Curtidora otro, etc. */
function emojiParaFuente(string $fuente): string {
    $map = [
        'Cámara Oviedo' => '🏛️',
        'Oviedo Emprende' => '📅',
        'Cámara Gijón' => '🏢',
        'Gijón Impulsa' => '🌱',
        'La Curtidora' => '🎪',
        'Club Calidad' => '⭐',
        'Innovasturias' => '🚀',
        'IDEPA' => '💼',
        'CEEI' => '🔗',
        'ASATA' => '📢',
        'Empresas de Asturias' => '🏭',
        'Empresas de Asturias - Agenda' => '📋',
        'El Referente' => '💡',
        'Instagram (ellassonvitamina)' => '📸',
    ];
    $f = trim($fuente);
    return $map[$f] ?? '📌';
}

function buildHtmlNewsletter(array $eventos, string $tituloSemana): string {
    $items = '';
    foreach ($eventos as $e) {
        $emoji = emojiParaFuente($e['fuente'] ?? '');
        $fechaHora = formatFechaHora($e['fecha_evento'] ?? null, $e['hora_evento'] ?? null);
        $rawTitulo = $e['titulo'] ?? '';
        $titulo = htmlspecialchars(cleanTitleForDisplay($rawTitulo), ENT_QUOTES, 'UTF-8');
        $url = trim($e['url_evento'] ?? '');
        $urlEsc = htmlspecialchars($url, ENT_QUOTES, 'UTF-8');
        $tituloConLink = ($url !== '' && str_starts_with($url, 'http'))
            ? "<a href=\"{$urlEsc}\" style=\"color:#166;text-decoration:none;\">{$titulo}</a>"
            : $titulo;
        $fuente = htmlspecialchars($e['fuente'] ?? '', ENT_QUOTES, 'UTF-8');
        $lugarStr = $e['lugar'] ?? '';
        $lugar = $lugarStr !== '' ? ' · ' . htmlspecialchars($lugarStr, ENT_QUOTES, 'UTF-8') : '';
        $desc = '';
        $snippet = cleanDescriptionSnippet($e['descripcion'] ?? null, $rawTitulo);
        if ($snippet !== null) {
            $desc = '<p style="margin:0.35em 0 0 0;color:#555;font-size:0.9em;line-height:1.4;">' . htmlspecialchars($snippet, ENT_QUOTES, 'UTF-8') . '</p>';
        }
        $items .= "<li style=\"margin-bottom:1.75em;padding-bottom:1.25em;border-bottom:1px solid #eee;line-height:1.5;\">"
            . "{$emoji} <strong>{$fechaHora}</strong> · {$tituloConLink} "
            . "<span style=\"color:#666;\">({$fuente}){$lugar}</span>{$desc}</li>";
    }
    $tituloEsc = htmlspecialchars($tituloSemana, ENT_QUOTES, 'UTF-8');
    return <<<HTML
<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"><title>Eventos Asturias</title></head>
<body style="font-family:Segoe UI,Arial,sans-serif;max-width:640px;margin:0 auto;padding:1.5em;">
<h1 style="color:#333;">Eventos de negocio, emprendimiento y tecnología en Asturias</h1>
<p style="margin-bottom:1.5em;">{$tituloEsc}</p>
<ul style="list-style:none;padding:0;margin:0;">
{$items}
</ul>
<p style="color:#666;font-size:0.85em;margin-top:1.5em;">Generado automáticamente. Próximos 15 días.</p>
</body>
</html>
HTML;
}

function buildTextNewsletter(array $eventos, string $tituloSemana): string {
    $lines = [$tituloSemana . "\n"];
    foreach ($eventos as $e) {
        $fechaHora = formatFechaHora($e['fecha_evento'] ?? null, $e['hora_evento'] ?? null);
        $titulo = cleanTitleForDisplay($e['titulo'] ?? '');
        $lines[] = $fechaHora . ' - ' . $titulo . ' - ' . ($e['url_evento'] ?? '') . ' (' . ($e['fuente'] ?? '') . ')';
    }
    return implode("\n", $lines);
}
