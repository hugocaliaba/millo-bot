def get_result_or_raise(response):
    """
    Extract result from API response or raise error if the call failed.

    When the API call is not successful, response.data() will be a dict
    with an 'error' attribute. This function checks for that and raises
    the error message if present.

    Args:
        response: The API response object

    Returns:
        The result from response.data().result

    Raises:
        Exception: If the response contains an error
    """
    data = response.data()
    if isinstance(data, dict) and 'error' in data:
        raise Exception(data['error'])
    return data.result
