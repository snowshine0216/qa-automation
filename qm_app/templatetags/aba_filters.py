from django import template
import json

register = template.Library()


@register.filter
def format_scenario(scenario_data):
    """Custom Django template filter to format scenario data properly"""
    if not scenario_data:
        return "N/A"

    try:
        # If it's already a string, try to parse it as JSON
        if isinstance(scenario_data, str):
            try:
                parsed = json.loads(scenario_data)
                if isinstance(parsed, list):
                    # Join list items with commas and limit length for display
                    formatted = ", ".join(str(item) for item in parsed)
                    if len(formatted) > 100:
                        return formatted[:97] + "..."
                    return formatted
                else:
                    # If it's not a list, convert to string
                    return str(parsed)[:100]
            except json.JSONDecodeError:
                # If it's not valid JSON, treat as plain string
                return str(scenario_data)[:100]
        elif isinstance(scenario_data, list):
            # Join list items with commas
            formatted = ", ".join(str(item) for item in scenario_data)
            if len(formatted) > 100:
                return formatted[:97] + "..."
            return formatted
        else:
            # Convert other types to string
            return str(scenario_data)[:100]
    except Exception:
        return str(scenario_data)[:100] if scenario_data else "N/A"


@register.filter
def format_scenario_for_modal(scenario_data):
    """Format scenario data for modal display"""
    if not scenario_data:
        return "No scenario data available"

    try:
        if isinstance(scenario_data, str):
            try:
                # Try to parse as JSON first
                parsed = json.loads(scenario_data)
                if isinstance(parsed, list):
                    # Join list items with newlines for better readability
                    return "\n".join(str(item) for item in parsed if item)
                else:
                    return str(parsed)
            except json.JSONDecodeError:
                # If it's not valid JSON, return as-is
                return scenario_data
        elif isinstance(scenario_data, list):
            # Join list items with newlines
            return "\n".join(str(item) for item in scenario_data if item)
        else:
            # Convert other types to string
            return str(scenario_data)
    except Exception as e:
        print(f"Error in format_scenario_for_modal: {e}")
        return str(scenario_data) if scenario_data else "No scenario data available"


@register.filter
def format_test_stats(failure):
    """Format test statistics as 'total:passed/failed'"""
    try:
        # Use get_attr helper for compatibility with both dict and ORM objects
        from qm_app.utils.helper import get_attr

        # Try various possible attribute names for compatibility
        total = (get_attr(failure, 'tot_nbr', None) or
                 get_attr(failure, 'total_nbr', None) or
                 get_attr(failure, 'total_tests', None) or 0)

        passed = (get_attr(failure, 'tot_nbr_passed', None) or
                  get_attr(failure, 'total_passed', None) or
                  get_attr(failure, 'passed_tests', None) or 0)

        # Ensure they're integers and not None
        total = int(total) if total is not None and total != '' else 0
        passed = int(passed) if passed is not None and passed != '' else 0

        failed = max(0, total - passed)
        return f"{total}:{passed}/{failed}"
    except Exception as e:
        # Debug: log what attributes the failure object actually has
        from qm_app.utils.helper import get_attr
        if hasattr(failure, '__dict__'):
            attrs = list(failure.__dict__.keys())
        elif isinstance(failure, dict):
            attrs = list(failure.keys())
        else:
            attrs = [attr for attr in dir(failure) if not attr.startswith('_')]

        # Also log some sample values
        sample_data = {}
        for attr in ['tot_nbr', 'tot_nbr_passed', 'os', 'test_name'][:5]:  # Limit to avoid spam
            sample_data[attr] = get_attr(failure, attr, 'NOT_FOUND')

        print(f"Debug: format_test_stats error: {e}")
        print(f"Debug: failure type: {type(failure)}")
        print(f"Debug: available attrs: {attrs[:10]}...")  # Limit output
        print(f"Debug: sample data: {sample_data}")
        return "0:0/0"


@register.filter
def get_failure_type_name(failure_type):
    """Get the descriptive name for failure type"""
    failure_type_map = {
        1: "New",
        2: "Repeat",
        3: "Similar",
        4: "Not Executed"
    }
    return failure_type_map.get(failure_type, "Unknown") if failure_type else "N/A"


@register.filter
def calculate_similarity_percentage(distance):
    """Calculate similarity percentage from distance: (2 - distance) / 2"""
    try:
        if distance is None:
            return "N/A"

        # Handle tuple case (extract first element if it's a tuple)
        if isinstance(distance, (tuple, list)):
            distance = distance[0] if len(distance) > 0 else 0

        # Convert to float
        dist_float = float(distance)

        # Special case: if distance is 0, similarity is 1.0 (perfect match)
        if dist_float == 0:
            return "1.00"

        # Calculate percentage: (2 - distance) / 2
        percentage = (2 - dist_float) / 2

        # Ensure percentage is between 0 and 1
        percentage = max(0, min(1, percentage))

        return f"{percentage:.2f}"
    except (ValueError, TypeError):
        return "N/A"


@register.filter
def should_show_similarity(failure):
    """Determine if similarity should be shown based on failure type and available data"""
    try:
        from qm_app.utils.helper import get_attr

        failure_type = get_attr(failure, 'failure_type', None)
        distance = get_attr(failure, 'distance', None)
        chroma_entries = get_attr(failure, 'chroma_entries', None)
        chroma_log = get_attr(failure, 'chroma_log', None)

        # Show similarity for Repeat (type 2) if it has log data, or for any failure with distance and log data
        if failure_type == 2:  # Repeat
            return bool(chroma_entries and chroma_log)
        elif distance is not None:  # Has distance data
            return bool(chroma_entries and chroma_log)

        return False
    except Exception:
        return False


@register.filter
def get_similarity_value(failure):
    """Get the similarity value, showing 1.00 for Repeat failures or using calculated distance"""
    try:
        from qm_app.utils.helper import get_attr

        failure_type = get_attr(failure, 'failure_type', None)
        distance = get_attr(failure, 'distance', None)

        # For Repeat failures, always show 1.00
        if failure_type == 2:
            return "1.00"

        # For Similar failures (type 3), subtract 0.05 from calculated similarity
        elif failure_type == 3:
            similarity = calculate_similarity_percentage(distance)
            if similarity != "N/A":
                try:
                    # Parse the similarity value and subtract 0.05
                    similarity_float = float(similarity)
                    adjusted_similarity = max(0, similarity_float - 0.05)
                    return f"{adjusted_similarity:.2f}"
                except (ValueError, TypeError):
                    return similarity
            return similarity

        # For others, use the calculated similarity
        return calculate_similarity_percentage(distance)
    except Exception:
        return "N/A"


@register.inclusion_tag('aba/partials/failure_table_row.html')
def render_failure_row(failure_group, section_id, is_first_group=False):
    """
    Render failure rows with proper OS/stats row merging
    """
    # Process the failure group to determine row spans
    processed_failures = []

    for i, failure in enumerate(failure_group):
        from qm_app.utils.helper import get_attr
        current_os = get_attr(failure, 'os', None) or "N/A"
        current_stats = format_test_stats(failure)

        # Determine if we should show OS/stats cells
        show_os_stats = True
        rowspan = 1

        if i > 0:
            # Compare with previous failure
            prev_failure = failure_group[i - 1]
            prev_os = get_attr(prev_failure, 'os', None) or "N/A"
            prev_stats = format_test_stats(prev_failure)

            if current_os == prev_os and current_stats == prev_stats:
                show_os_stats = False

        # If this is the first occurrence of this OS/stats combo, calculate rowspan
        if show_os_stats:
            for j in range(i + 1, len(failure_group)):
                next_failure = failure_group[j]
                next_os = get_attr(next_failure, 'os', None) or "N/A"
                next_stats = format_test_stats(next_failure)

                if next_os == current_os and next_stats == current_stats:
                    rowspan += 1
                else:
                    break

        processed_failures.append({
            'failure': failure,
            'show_os_stats': show_os_stats,
            'rowspan': rowspan,
            'current_os': current_os,
            'current_stats': current_stats,
            'is_first_in_group': i == 0
        })

    return {
        'processed_failures': processed_failures,
        'section_id': section_id,
        'failure_group_length': len(failure_group)
    }


@register.filter
def get_unique_owners(failure_groups):
    """Extract unique owners from all failure groups for the filter dropdown"""
    owners = set()

    try:
        if not failure_groups:
            return []

        # Handle different data structures
        if isinstance(failure_groups, (list, tuple)):
            for group in failure_groups:
                if isinstance(group, (list, tuple)):
                    # Group is a list of failures
                    for failure in group:
                        owner = get_failure_owner(failure)
                        if owner and owner != "N/A":
                            owners.add(owner)
                else:
                    # Group is a single failure
                    owner = get_failure_owner(group)
                    if owner and owner != "N/A":
                        owners.add(owner)

        # Return sorted list of unique owners
        return sorted(list(owners))
    except Exception as e:
        print(f"Error in get_unique_owners: {e}")
        return []


def get_failure_owner(failure):
    """Helper function to get owner name from a failure object"""
    try:
        from qm_app.utils.helper import get_attr

        # Try different possible owner attribute names
        owner = (get_attr(failure, 'fullname', None) or
                 get_attr(failure, 'owner', None) or
                 get_attr(failure, 'owner_name', None) or
                 get_attr(failure, 'user_name', None))

        return owner.strip() if owner else "N/A"
    except Exception:
        return "N/A"


@register.filter
def div(value, arg):
    """Divide one number by another, handling division by zero"""
    try:
        value_num = float(value) if value is not None else 0
        arg_num = float(arg) if arg is not None else 1

        if arg_num == 0:
            return 0

        return value_num / arg_num
    except (ValueError, TypeError):
        return 0


@register.simple_tag
def get_all_unique_owners(new_failures=None, similar_failures=None, repeat_failures=None, not_executed_failures=None):
    """Get all unique owners from all failure categories"""
    owners = set()

    # Collect owners from all failure categories
    for failure_group in [new_failures, similar_failures, repeat_failures, not_executed_failures]:
        if failure_group:
            group_owners = get_unique_owners(failure_group)
            owners.update(group_owners)

    return sorted(list(owners))
