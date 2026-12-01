SUNAT_DISTRICT_NAMES = {
    '040104': 'CERRO COLORADO',
}


def origin_point(subsidiary):
    """Ubigeo SUNAT del punto de partida.

    La sede de Pachacutec quedo grabada como 040601 Chuquibamba. En el catalogo
    de SUNAT esa direccion es Cerro Colorado, 040104. El catalogo local ademas
    rotula 040104 como Characato, asi que el nombre se toma del padron oficial.
    """
    address = (subsidiary.address or '').strip() if subsidiary is not None else ''
    ubigeo = (subsidiary.district_id or '').strip() if subsidiary is not None else ''
    name = ''
    district = getattr(subsidiary, 'district', None) if subsidiary is not None else None
    if district is not None:
        name = (district.description or '').strip()
    if 'PACHACUTEC' in address.upper():
        ubigeo = '040104'
    if ubigeo in SUNAT_DISTRICT_NAMES:
        name = SUNAT_DISTRICT_NAMES[ubigeo]
    return ubigeo, name, address
