from qm_app.models import ABATestResult
from qm_app.utils.timezone_utils import prepare_datetime_for_db


def update_aba_test_result(test_result_id, **data):
    """
    Helper function to safely update an ABATestResult record with timezone-aware datetimes.
    Use this function instead of direct model updates to avoid timezone warnings.
    
    Args:
        test_result_id: The primary key of the test result to update
        **data: The fields to update
        
    Returns:
        The updated ABATestResult instance
    """
    # Get the instance
    test_result = ABATestResult.objects.get(test_result_id=test_result_id)
    
    # Process all datetime fields
    datetime_fields = ['start_time', 'end_time', 'note_mod_time', 'data_refresh_ts']
    
    for field in datetime_fields:
        if field in data and data[field] is not None:
            data[field] = prepare_datetime_for_db(data[field])
    
    # Update the fields
    for field, value in data.items():
        setattr(test_result, field, value)
    
    # Save the instance (which will also call our timezone-aware save method)
    test_result.save()
    
    return test_result


def create_aba_test_result(**data):
    """
    Helper function to safely create an ABATestResult record with timezone-aware datetimes.
    Use this function instead of direct model creation to avoid timezone warnings.
    
    Args:
        **data: The fields for the new record
        
    Returns:
        The new ABATestResult instance
    """
    # Process all datetime fields
    datetime_fields = ['start_time', 'end_time', 'note_mod_time', 'data_refresh_ts']
    
    for field in datetime_fields:
        if field in data and data[field] is not None:
            data[field] = prepare_datetime_for_db(data[field])
    
    # Create and return the instance
    return ABATestResult.objects.create(**data) 