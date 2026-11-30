{# Cada cliente tiene su propio esquema (dataset en BigQuery): sus datos nunca se mezclan. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- set cliente = var('cliente') | string -%}
    {%- if not modules.re.match('^[a-z][a-z0-9_]{1,40}$', cliente) -%}
        {{ exceptions.raise_compiler_error("Nombre de cliente no válido: '" ~ cliente ~ "'. Usa minúsculas, números y _ (ej. gestor_a).") }}
    {%- endif -%}
    {{ cliente }}
{%- endmacro %}
